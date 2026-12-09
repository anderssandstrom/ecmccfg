#include "hardwareProfile.h"
#include <iocsh.h>
#include <epicsExport.h>
#include <epicsEnv.h>
#include <cstdio>
#include <cstdlib>
namespace {
const char* get(const std::string& key) {
    const char* v = std::getenv(key.c_str()); return v ? v : "";
}
const char* const keys[] = {"TYPE","SOURCE","BITS","ABS_BITS","POSITION","DENOM","CONTROL","STATUS","SETPOINT",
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
const iocshArg args[]={{"part",iocshArgString},{"master",iocshArgInt},{"slave",iocshArgInt},{"channel",iocshArgInt},
 {"mode",iocshArgString},{"feedback",iocshArgString},{"indexHome",iocshArgInt}};
const iocshArg* const ptrs[]={&args[0],&args[1],&args[2],&args[3],&args[4],&args[5],&args[6]};
const iocshFuncDef def={"ecmcResolveHardwareProfile",7,ptrs};
}
static void hardwareProfileRegister() { iocshRegister(&def,call); }
epicsExportRegistrar(hardwareProfileRegister);
