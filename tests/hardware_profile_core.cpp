#include "hardwareProfile.h"
#include <cassert>
int main() {
 using namespace hwProfile;
 Fields caps={{"MODE","1"},{"ENC2","1"},{"INPUTS","1"},{"TP","1"}};
 auto d=resolve("scripts","EL7062","ED7062_OPT",0,19,2,"drive","CSP","openloop",false,caps);
 assert(d.at("SETPOINT")=="ec0.s19.positionSetpoint02");
 auto e=resolve("scripts","EL7062","ED7062_OPT",0,19,2,"encoder","CSP","incremental",true,caps);
 assert(e.at("DESC")=="Incremental");
 auto ol=resolve("scripts","EL7062","ED7062_OPT",0,19,2,"encoder","CSP","openloop",false,caps);
 assert(ol.at("DESC")=="Openloop");
 assert(ol.at("POSITION")=="ec0.s19.positionActual02");
 assert(resolve("scripts","EL7041","EL7041-0052",0,14,1,"encoder","CSV","openloop",false,{}).at("DESC")=="Openloop");
 assert(resolve("scripts","EL5042","EL5042",0,9,1,"encoder","CSV","openloop",false,{}).at("DESC")=="BISS-C");
 assert(resolve("scripts","EL5102","EL5102",0,10,1,"encoder","CSV","openloop",false,{}).at("DESC")=="Incremental");
 assert(resolve("scripts","EL7201_RES","EL7201_STD",0,13,1,"encoder","CSV","openloop",false,{}).at("DESC")=="Resolver");
 assert(resolve("scripts","EL7211_OCT","EL7211-9014_STD",0,17,1,"encoder","CSV","openloop",false,{}).at("DESC")=="OCT");
 assert(e.at("POSITION")=="ec0.s19.positionActual02_2");
 assert(e.at("LATCH_POSITION")=="ec0.s19.touchProbePositionPos02_1");
 auto i=resolve("scripts","EL7041","EL7041-0052",0,14,1,"input","CSV","openloop",false,{});
 assert(i.at("FORWARD")=="ec0.s14.driveStatus01.12");
 bool rejected=false;
 try { resolve("scripts","EL7062","ED7062_OPT",0,19,2,"drive","CSV","openloop",false,caps); }
 catch(const std::runtime_error&) { rejected=true; }
 assert(rejected);
 caps["ENC2"]="0"; rejected=false;
 try { resolve("scripts","EL7062","ED7062_OPT",0,19,2,"encoder","CSP","incremental",true,caps); }
 catch(const std::runtime_error&) { rejected=true; }
 assert(rejected);
 Fields servo={{"MODE","0"},{"INFO2","0"},{"TP","1"}};
 auto si=resolve("scripts","EL7211_OCT","EL7211-9014_OPT",0,17,1,"input","CSV","openloop",false,servo);
 assert(si.at("FORWARD")=="ec0.s17.binaryInputs01.1");
 assert(si.at("BACKWARD")=="ec0.s17.binaryInputs01.0");
 servo["INFO2"]="1";
 si=resolve("scripts","EL7211_OCT","EL7211-9014_OPT",0,17,1,"input","CSV","openloop",false,servo);
 assert(si.at("FORWARD")=="ec0.s17.touchProbeStatus01.15");
 assert(si.at("BACKWARD")=="ec0.s17.touchProbeStatus01.7");
 servo["TP"]="0"; rejected=false;
 try {resolve("scripts","EL7211_OCT","EL7211-9014_OPT",0,17,1,"input","CSV","openloop",false,servo);}
 catch(const std::runtime_error&) {rejected=true;}
 assert(rejected);
}
