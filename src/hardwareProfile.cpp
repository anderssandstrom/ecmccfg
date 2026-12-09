#include "hardwareProfile.h"
#include "hardwareProfileYaml.h"
#include <unistd.h>
#include <iterator>
#include <iocsh.h>
#include <epicsExport.h>
#include <envDefs.h>
#include <cstdio>
#include <cstdlib>
namespace {
const char* get(const std::string& key) {
    const char* v = std::getenv(key.c_str()); return v ? v : "";
}
const char* const keys[] = {"DESC","TYPE","SOURCE","BITS","ABS_BITS","POSITION","DENOM","CONTROL","STATUS","SETPOINT",
 "ENABLE","ENABLED","RESET","WARNING","REDUCE_TORQUE","REDUCE_TORQUE_ENABLE","ERROR0","ERROR1","ERROR2","READY",
 "LATCH_POSITION","LATCH_CONTROL","LATCH_STATUS","LATCH_ARM_CMD","LATCH_ARM_BITS","FORWARD","BACKWARD"};
void call(const iocshArgBuf* a) {
    const std::string prefix = "ECMC_HP_";
    // Clear previous selection, including on failure. Caller must check OK.
    epicsEnvSet("ECMC_HP_OK","0");
    for (auto key : keys) epicsEnvUnset((prefix+key).c_str());
    try {
        const int m=a[1].ival,s=a[2].ival,c=a[3].ival;
        const std::string reg="M"+std::to_string(m)+"_S"+std::to_string(s);
        const std::string base="ECMC_HW_"+reg+"_CH"+std::to_string(c)+"_";
        hwProfile::Fields caps;
        for(auto k: {"MODE","INPUTS","ENC2","TP","INFO2","ENC_STAT"}) caps[k]=get(base+k);
        const auto f=hwProfile::resolve(get("ecmccfg_DIR"),get("ECMC_HW_"+reg),get("ECMC_HW_SCRIPT_"+reg),m,s,c,
            a[0].sval?a[0].sval:"",a[4].sval?a[4].sval:"CSV",a[5].sval?a[5].sval:"openloop",a[6].ival!=0,caps);
        for (const auto& kv : f) epicsEnvSet((prefix+kv.first).c_str(),kv.second.c_str());
        epicsEnvSet("ECMC_HP_OK","1");
    } catch(const std::exception& e) { std::fprintf(stderr,"ecmcResolveHardwareProfile: %s\n",e.what()); }
}
void expandCall(const iocshArgBuf* a) {
    epicsEnvSet("ECMC_HP_OK","0");
    epicsEnvUnset("ECMC_HP_FILE");
    epicsEnvUnset("ECMC_HP_TEMP");
    std::string path;
    try {
        if(!a[0].sval||!a[1].sval) throw std::runtime_error("input file and temporary directory required");
        std::ifstream in(a[0].sval,std::ios::binary);
        if(!in) throw std::runtime_error("cannot read YAML file");
        std::string original((std::istreambuf_iterator<char>(in)),std::istreambuf_iterator<char>()),out;
        if(hwProfile::expandYaml(original,out,get("ecmccfg_DIR"),[](const std::string& k){return std::string(get(k));})) {
            std::string pattern=std::string(a[1].sval)+"/hwprofile-XXXXXX";
            std::vector<char> buf(pattern.begin(),pattern.end());buf.push_back(0);
            int fd=mkstemp(buf.data());
            if(fd<0)throw std::runtime_error("cannot create temporary profile YAML");
            path=buf.data();
            FILE* fp=fdopen(fd,"wb");
            if(!fp){close(fd);throw std::runtime_error("cannot open temporary profile YAML");}
            bool ok=fwrite(out.data(),1,out.size(),fp)==out.size();
            if(fclose(fp)!=0||!ok)throw std::runtime_error("cannot write temporary profile YAML");
            epicsEnvSet("ECMC_HP_TEMP",path.c_str());
            epicsEnvSet("ECMC_HP_FILE",path.c_str());
        } else epicsEnvSet("ECMC_HP_FILE",a[0].sval);
        epicsEnvSet("ECMC_HP_OK","1");
    } catch(const std::exception& e) {
        if(!path.empty()) unlink(path.c_str());
        std::fprintf(stderr,"ecmcExpandHardwareProfiles: %s\n",e.what());
    }
}
const iocshArg expandArgs[]={{"file",iocshArgString},{"tempDir",iocshArgString}};
const iocshArg* const expandPtrs[]={&expandArgs[0],&expandArgs[1]};
const iocshFuncDef expandDef={"ecmcExpandHardwareProfiles",2,expandPtrs};
const iocshArg args[]={{"part",iocshArgString},{"master",iocshArgInt},{"slave",iocshArgInt},{"channel",iocshArgInt},
 {"mode",iocshArgString},{"feedback",iocshArgString},{"indexHome",iocshArgInt}};
const iocshArg* const ptrs[]={&args[0],&args[1],&args[2],&args[3],&args[4],&args[5],&args[6]};
const iocshFuncDef def={"ecmcResolveHardwareProfile",7,ptrs};
}
static void hardwareProfileRegister() { iocshRegister(&def,call); iocshRegister(&expandDef,expandCall); }
epicsExportRegistrar(hardwareProfileRegister);
