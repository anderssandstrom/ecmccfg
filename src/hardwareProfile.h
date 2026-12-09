// Startup-only hardware profile selection. No ECMC or ECB dependencies.
#ifndef ECMCCFG_HW_PROFILE_H
#define ECMCCFG_HW_PROFILE_H
#include <map>
#include <string>
#include <stdexcept>
namespace hwProfile {
using Fields = std::map<std::string, std::string>;
inline bool starts(const std::string& s, const std::string& p) {
    return s.compare(0, p.size(), p) == 0;
}
inline Fields resolve(const std::string& component, const std::string& script,
                      int master, int slave, int channel, const std::string& part,
                      const std::string& mode, const std::string& feedback,
                      bool indexHome, const Fields& caps) {
    const auto cap = [&](const std::string& k) {
        auto i = caps.find(k); return i == caps.end() ? std::string() : i->second;
    };
    const bool step = starts(component,"EL7031") || starts(component,"EL7037") ||
                      starts(component,"EL7041") || starts(component,"EL7047");
    const bool dual = starts(component,"EL7062");
    const bool servo = starts(component,"EL7201") || starts(component,"EL7211") || starts(component,"EL7221");
    const bool biss = starts(component,"EL5042");
    const bool inc1 = starts(component,"EL5101");
    const bool inc2 = starts(component,"EL5102");
    const bool inc3 = component == "EL5112_ABC" || component == "EL5112_ABC_DC32" ||
                      component == "EL5112_ABC_DC64";
    const bool sincos = starts(component,"EL5021");
    if (master < 0 || slave < 0 || channel < 1 || channel > ((dual || biss || inc2) ? 2 : 1))
        throw std::runtime_error("invalid hardware selector");
    if (!(step || dual || servo || biss || inc1 || inc2 || inc3 || sincos))
        throw std::runtime_error("unsupported hardware: " + component);
    const bool opt = script.find("OPT") != std::string::npos;
    std::string variant = script.find("CSP") != std::string::npos ? "CSP" : "CSV";
    if (opt) {
        if (!(dual || servo) || (cap("MODE") != "0" && cap("MODE") != "1"))
            throw std::runtime_error("unsupported or missing OPT channel mode");
        variant = cap("MODE") == "0" ? "CSV" : "CSP";
    }
    const std::string p = "ec" + std::to_string(master) + ".s" + std::to_string(slave) + ".";
    const std::string ch = channel == 1 ? "01" : "02";
    Fields f;
    if (part == "drive") {
        if (!(step || dual || servo) || (step && mode != "CSV") || mode != variant ||
            script.find("POSIF") != std::string::npos || script.find("CST") != std::string::npos)
            throw std::runtime_error("drive hardware/mode mismatch: " + script + " / " + mode);
        f = {{"TYPE",step?"0":"1"},{"CONTROL",p+"driveControl"+ch},{"STATUS",p+"driveStatus"+ch},
             {"SETPOINT",p+(mode=="CSV"?"velocitySetpoint":"positionSetpoint")+ch},
             {"DENOM",step?"32768":mode=="CSV"?"2147483648":"1048576"}};
        if (step) {
            f["ENABLE"]="0"; f["ENABLED"]="1"; f["RESET"]="1"; f["WARNING"]="2";
            f["REDUCE_TORQUE"]="2"; f["REDUCE_TORQUE_ENABLE"]="1";
            f["ERROR0"]="3"; f["ERROR1"]=(starts(component,"EL7037")||starts(component,"EL7047"))?"7":"13";
            if(f["ERROR1"]=="7") f["ERROR2"]="13";
        }
    } else if (part == "encoder") {
        f = {{"TYPE",servo||biss?"1":"0"},{"SOURCE","0"},{"BITS",step?"16":inc1&&script.find("32bit")==std::string::npos?"16":"32"},
             {"ABS_BITS",servo||biss?"32":"0"},{"POSITION",p+"positionActual"+ch}};
        if (step) f["DENOM"]="12800";
        if (dual||servo) f["DENOM"]="1048576";
        if (dual && feedback=="incremental") {
            if(opt && cap("ENC2")!="1") throw std::runtime_error("Encoder2 PDO unavailable");
            f["POSITION"]+="_2";
        } else if (dual && feedback!="openloop") throw std::runtime_error("unsupported feedback");
        if (biss) {
            f["STATUS"]=p+"encoderStatus"+ch; f["READY"]="2"; f["WARNING"]="0";
            f["ERROR0"]="1"; f["ERROR1"]="13";
        }
        if (indexHome) {
            if (dual) {
                if(feedback!="incremental" || (opt && cap("TP")!="1"))
                    throw std::runtime_error("index homing requires incremental feedback and touch probe");
                f["CONTROL"]=p+"touchProbeControl"+ch; f["STATUS"]=p+"touchProbeStatus"+ch;
                f["LATCH_POSITION"]=p+"touchProbePositionPos"+ch+"_1";
                f["LATCH_CONTROL"]="0"; f["LATCH_STATUS"]="1"; f["LATCH_ARM_CMD"]="17"; f["LATCH_ARM_BITS"]="5";
            } else if (inc1||inc2||inc3) {
                if(inc1 && script.find("0011")!=std::string::npos) throw std::runtime_error("scalar latch unavailable");
                f["CONTROL"]=p+"encoderControl"+ch; f["STATUS"]=p+"encoderStatus"+ch;
                f["LATCH_POSITION"]=p+"encoderLatchPosition"+ch;
                f["LATCH_CONTROL"]="0"; f["LATCH_STATUS"]="0"; f["LATCH_ARM_CMD"]="1"; f["LATCH_ARM_BITS"]="1";
            }
        }
    } else if (part == "input") {
        if (step) { f["FORWARD"]=p+"driveStatus01.12"; f["BACKWARD"]=p+"driveStatus01.11"; }
        else if (dual && (!opt || cap("INPUTS")=="1")) {
            f["FORWARD"]=p+"binaryInputs"+ch+".1"; f["BACKWARD"]=p+"binaryInputs"+ch+".0";
        } else throw std::runtime_error("hardware limits unavailable; explicit links required");
    } else throw std::runtime_error("unknown profile part");
    return f;
}
}
#endif
