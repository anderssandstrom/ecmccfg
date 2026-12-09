// Restricted block-mapping editor for explicitly selected hardware profiles.
// Legacy documents are never rewritten. Profile sections use plain block keys.
#ifndef ECMCCFG_HW_PROFILE_YAML_H
#define ECMCCFG_HW_PROFILE_YAML_H
#include "hardwareProfile.h"
#include <functional>
#include <set>
#include <algorithm>
namespace hwProfile {
using Env = std::function<std::string(const std::string&)>;
struct YLine {
    std::string text,key,val;
    int indent=0;
};
inline std::string uncomment(const std::string& s) {
    char quote=0;
    for(size_t i=0;i<s.size();++i) {
        char c=s[i];
        if(quote) {
            if(c=='\\'&&quote=='"'&&i+1<s.size()) {++i;continue;}
            if(c==quote) {
                if(quote=='\''&&i+1<s.size()&&s[i+1]=='\'') {++i;continue;}
                quote=0;
            }
        } else if((c=='\''||c=='"')&&(i==0||std::isspace(static_cast<unsigned char>(s[i-1])))) quote=c;
        else if(c=='#'&&(i==0||std::isspace(static_cast<unsigned char>(s[i-1])))) return trim(s.substr(0,i));
    }
    return trim(s);
}
inline YLine parseLine(const std::string& s) {
    YLine l; l.text=s;
    while(size_t(l.indent)<s.size()&&s[l.indent]==' ') ++l.indent;
    auto t=uncomment(s.substr(l.indent));auto p=t.find(':');
    if(p==std::string::npos||p==0) return l;
    auto k=t.substr(0,p);
    for(char c:k) if(!std::isalnum(static_cast<unsigned char>(c))&&c!='_') return l;
    if(p+1<t.size()&&!std::isspace(static_cast<unsigned char>(t[p+1]))) return l;
    l.key=k;l.val=trim(t.substr(p+1));return l;
}
inline std::string scalar(std::string s,const Env& env) {
    s=trim(s);
    if(s.size()>=2&&((s.front()=='"'&&s.back()=='"')||(s.front()=='\''&&s.back()=='\''))) s=s.substr(1,s.size()-2);
    if(starts(s,"$(")||starts(s,"$\x7b")) {
        const char close=s[1]=='('?')':'}';
        if(s.back()!=close) throw std::runtime_error("invalid selector macro "+s);
        auto body=s.substr(2,s.size()-3);auto p=body.find('=');
        auto k=body.substr(0,p);auto v=env(k);
        if(v.empty()&&p!=std::string::npos) v=body.substr(p+1);
        if(v.empty()) throw std::runtime_error("undefined selector macro "+k);
        s=v;
    }
    return s;
}
inline int number(const std::string& s) {
    if(s.empty()||s.find_first_not_of("0123456789")!=std::string::npos)
        throw std::runtime_error("invalid numeric selector "+s);
    return std::stoi(s);
}
struct Block {
    size_t start=0,end=0;
    int indent=2;
    bool exists=false;
    std::map<std::string,size_t> keys;
};
inline Block block(const std::vector<YLine>& ls,const std::string& key,size_t begin,size_t end,int level) {
    Block b;
    for(size_t i=begin;i<end;++i) if(ls[i].indent==level&&ls[i].key==key) {
        if(b.exists) throw std::runtime_error("duplicate YAML section "+key);
        b.exists=true;b.start=i;b.end=end;
    }
    if(!b.exists) return b;
    if(!ls[b.start].val.empty()) throw std::runtime_error("profile section must be a block mapping: "+key);
    for(size_t i=b.start+1;i<end;++i) {
        if(uncomment(ls[i].text).empty()) continue;
        if(ls[i].indent<=level) {b.end=i;break;}
    }
    b.indent=level+2;
    for(size_t i=b.start+1;i<b.end;++i) if(!uncomment(ls[i].text).empty()) {
        b.indent=ls[i].indent;break;
    }
    for(size_t i=b.start+1;i<b.end;++i) if(ls[i].indent==b.indent&&!uncomment(ls[i].text).empty()) {
        if(ls[i].key.empty()) throw std::runtime_error("unsupported profile mapping syntax: "+ls[i].text);
        if(!b.keys.emplace(ls[i].key,i).second) throw std::runtime_error("duplicate profile key "+ls[i].key);
    }
    return b;
}
inline std::string field(const std::vector<YLine>& ls,const Block& b,const std::string& k,const std::string& fallback="") {
    auto i=b.keys.find(k);return i==b.keys.end()?fallback:ls[i->second].val;
}
inline bool has(const Block& b,const std::string& k) {return b.keys.count(k)!=0;}
inline bool selectorCandidate(const std::vector<YLine>& ls) {
    // Scan only top-level drive/encoder/input blocks; no interpretation of legacy YAML.
    std::string section;
    for(const auto& l:ls) {
        if(uncomment(l.text).empty()) continue;
        if(l.indent==0) section=l.key;
        else if((section=="drive"||section=="encoder"||section=="input")&&l.key=="slave") return true;
    }
    return false;
}
inline bool expandYaml(const std::string& original,std::string& output,const std::string& dir,const Env& env) {
    std::istringstream in(original);std::vector<YLine> ls;std::string line;
    while(std::getline(in,line)) ls.push_back(parseLine(line));
    output=original;
    if(!selectorCandidate(ls)) return false;
    const size_t n=ls.size();
    auto drive=block(ls,"drive",0,n,0),enc=block(ls,"encoder",0,n,0),input=block(ls,"input",0,n,0),axis=block(ls,"axis",0,n,0);
    if(!has(drive,"slave")&&!has(enc,"slave")&&!has(input,"slave")) return false;
    std::set<size_t> remove;std::map<size_t,std::vector<std::string>> insert;
    auto add=[&](const Block& b,const std::string& k,const std::string& v) {
        if(!has(b,k)) insert[b.end].push_back(std::string(b.indent,' ')+k+": "+v);
    };
    auto mode=scalar(field(ls,axis,"mode","CSV"),env);
    for(char& c:mode)c=std::toupper(static_cast<unsigned char>(c));
    for(auto part:{"drive","encoder","input"}) {
        const std::string p=part;
        Block b=p=="drive"?drive:p=="encoder"?enc:input;
        bool inherited=p=="input"&&!has(b,"slave")&&has(drive,"slave");
        if(!has(b,"slave")&&!inherited) continue;
        Block sel=inherited?drive:b;
        if(p=="input"&&!b.exists) {b.end=n;b.indent=2;}
        auto get=[&](const std::string& k,const std::string& fallback) {
            return scalar(field(ls,b,k,field(ls,sel,k,fallback)),env);
        };
        int m=number(get("master",env("ECMC_EC_MASTER_ID").empty()?"0":env("ECMC_EC_MASTER_ID")));
        int s=number(get("slave","")),c=number(get("channel","1"));
        auto reg="M"+std::to_string(m)+"_S"+std::to_string(s),base="ECMC_HW_"+reg+"_CH"+std::to_string(c)+"_";
        Fields caps;for(auto k:{"MODE","INPUTS","ENC2","TP","INFO2","ENC_STAT"})caps[k]=env(base+k);
        auto component=env("ECMC_HW_"+reg),script=env("ECMC_HW_SCRIPT_"+reg);
        if(script.empty())script=component;
        for(auto k:{"slave","master","channel","feedback"}) if(has(b,k)) remove.insert(b.keys.at(k));
        auto nested=[&](const std::string& k){return b.exists?block(ls,k,b.start+1,b.end,b.indent):Block{};};
        auto lim=nested("limit");
        bool both=has(lim,"forward")&&has(lim,"backward");
        bool swap=false;
        if(has(lim,"swap")) {
            auto v=scalar(field(ls,lim,"swap"),env);for(char& x:v)x=std::tolower(static_cast<unsigned char>(x));
            if(v=="1"||v=="true"||v=="yes"||v=="on") swap=true;
            else if(v!="0"&&v!="false"&&v!="no"&&v!="off") throw std::runtime_error("invalid limit swap");
            remove.insert(lim.keys.at("swap"));
        }
        // Explicit input links need no hardware defaults, including servo terminals without inputs.
        if(p=="input"&&both&&!swap) continue;
        auto home=nested("homing");
        auto ht=scalar(field(ls,home,"type","0"),env);
        auto f=resolve(dir,component,script,m,s,c,p,mode,get("feedback","openloop"),ht=="11"||ht=="12",caps);
        if(p=="input") {
            if(!b.exists) insert[n].push_back("input:");
            if(!lim.exists) {lim.end=b.end;lim.indent=b.indent+2;insert[b.end].push_back(std::string(b.indent,' ')+"limit:");}
            if(swap) std::swap(f["FORWARD"],f["BACKWARD"]);
            add(lim,"forward",f.at("FORWARD"));add(lim,"backward",f.at("BACKWARD"));
            continue;
        }
        // Complete existing nested blocks before inserting parent defaults.
        if(f.count("LATCH_POSITION") && nested("latch").exists) {
            auto latch=nested("latch");
            for(const auto& kv:Fields{{"LATCH_POSITION","position"},{"LATCH_CONTROL","control"},{"LATCH_STATUS","status"},{"LATCH_ARM_CMD","armCmd"},{"LATCH_ARM_BITS","armBits"}})
                add(latch,kv.second,f.at(kv.first));
        }
        const Fields names={{"DESC","desc"},{"TYPE","type"},{"SOURCE","source"},{"BITS","bits"},{"ABS_BITS","absBits"},
            {"POSITION","position"},{"DENOM","denominator"},{"CONTROL","control"},{"STATUS","status"},
            {"SETPOINT","setpoint"},{"ENABLE","enable"},{"ENABLED","enabled"},{"RESET","reset"},{"WARNING","warning"},
            {"REDUCE_TORQUE","reduceTorque"},{"REDUCE_TORQUE_ENABLE","reduceTorqueEnable"},{"READY","ready"}};
        for(const auto& kv:names)if(f.count(kv.first))add(b,kv.second,kv.first=="REDUCE_TORQUE_ENABLE"?(f.at(kv.first)=="1"?"true":"false"):f.at(kv.first));
        if(f.count("ERROR0")&&!has(b,"error")) {
            insert[b.end].push_back(std::string(b.indent,' ')+"error:");
            for(auto k:{"ERROR0","ERROR1","ERROR2"})if(f.count(k))insert[b.end].push_back(std::string(b.indent+2,' ')+"- "+f.at(k));
        }
        if(f.count("LATCH_POSITION") && !nested("latch").exists) {
            auto latch=nested("latch");
            if(!latch.exists){latch.end=b.end;latch.indent=b.indent+2;insert[b.end].push_back(std::string(b.indent,' ')+"latch:");}
            for(const auto& kv:Fields{{"LATCH_POSITION","position"},{"LATCH_CONTROL","control"},{"LATCH_STATUS","status"},{"LATCH_ARM_CMD","armCmd"},{"LATCH_ARM_BITS","armBits"}})
                add(latch,kv.second,f.at(kv.first));
        }
    }
    std::ostringstream out;
    for(size_t i=0;i<=n;++i) {
        for(const auto& s:insert[i])out<<s<<'\n';
        if(i<n&&!remove.count(i))out<<ls[i].text<<'\n';
    }
    output=out.str();return true;
}
}
#endif
