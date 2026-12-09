#include "hardwareProfileYaml.h"
#include <cassert>
int main(){
 using namespace hwProfile;
 Fields vars={{"DRV","14"},{"ECMC_HW_M0_S14","EL7041"},{"ECMC_HW_SCRIPT_M0_S14","EL7041-0052"}};
 Env env=[&](const std::string& k){return value(vars,k);};
 std::string out;
 const std::string old="drive: {type: 0, control: old}\nencoder:\n  position: abc\n# keep this exactly";
 assert(!expandYaml(old,out,"scripts",env)&&out==old);
 assert(expandYaml("axis:\n  mode: CSV\ndrive:\n  slave: $(DRV)\n  denominator: 123\nencoder:\n  slave: 14\ninput:\n  limit:\n    swap: true\n",out,"scripts",env)==true);
 assert(out.find("desc: Openloop")!=std::string::npos);
 assert(out.find("denominator: 123")!=std::string::npos);
 assert(out.find("driveStatus01.11")!=std::string::npos);
 assert(out.find("slave:")==std::string::npos);
 assert(out.find("swap:")==std::string::npos);
 assert(expandYaml("encoder:\n  slave: 14\n  desc: Custom\n",out,"scripts",env));
 assert(out.find("desc: Custom")!=std::string::npos);
 assert(out.find("desc: Openloop")==std::string::npos);
 bool rejected=false;try{expandYaml("drive:\n  slave: 99\n",out,"scripts",env);}catch(const std::runtime_error&){rejected=true;}assert(rejected);
}
