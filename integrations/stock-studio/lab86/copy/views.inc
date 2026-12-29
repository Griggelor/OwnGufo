#include <atomic>
#include <thread>
#include <unordered_map>
#include <memory>
#include <string>
#include <fstream>

std::ofstream trace86;
std::size_t ntrace86=0;
void Compare86(std::size_t match,History ids,bool json) {
  trace86 << match << ' ' << json;
  for(auto id:ids) trace86 << ' ' << id;
  trace86 << '\n';
  ++ntrace86;
}

std::atomic<std::size_t> live86{0};
template<class T> struct Count86 {
  using value_type=T;
  Count86() = default;
  template<class U> Count86(const Count86<U>&) {}
  template<class U> bool operator==(const Count86<U>&) const { return true; }
  T* allocate(std::size_t n) {
    auto* p=std::allocator<T>{}.allocate(n);
    live86+=n*sizeof(T);
    return p;
  }
  void deallocate(T* p,std::size_t n) {
    live86-=n*sizeof(T);
    std::allocator<T>{}.deallocate(p,n);
  }
};
using Index86=std::vector<std::uint32_t,Count86<std::uint32_t>>;
using Map86=std::unordered_map<std::uint64_t,std::uint32_t,std::hash<std::uint64_t>,
    std::equal_to<std::uint64_t>,Count86<std::pair<const std::uint64_t,std::uint32_t>>>;

namespace model86::text {
using TokenId=std::uint32_t;
struct Tokenizer {
  bool fail=false;
  std::atomic<bool> pause{false};
  unsigned VocabSize() const { return 257; }
  bool IsSpecial(unsigned t) const { return t==256; }
  std::string TokenBytes(unsigned id) const {
    Expect(id<256,"unexpected token");
    return std::string(1,char(id));
  }
  void EncodeOrdinary(const std::string& text,std::vector<TokenId>* out) const {
    while(pause) std::this_thread::yield();
    if(fail) throw std::runtime_error("injected");
    for(unsigned char c:text) out->push_back(c);
  }
};
}
#define nemochonk model86
#include "src/models/nemochonk_nano/text/nemochonk_copy_views.cpp"
namespace tests86 {
#include "tests.inc"
}
#undef nemochonk

using Views86=model86::text::CopyViews;
using Prompt86=std::vector<std::uint32_t>;
struct NemoChonkSlot {
  std::shared_ptr<const Views86> value;
  auto copy_views() const { return value; }
};
#include "select.inc"

Prompt86 Bytes86(const std::string& text) {
  Prompt86 out;
  for(unsigned char c:text) out.push_back(c);
  return out;
}

void Boundaries86() {
  tests86::LineNumbers();
  tests86::Views();
  Expect(!tests86::failures,"upstream views");
  for(unsigned separator : {256u,257u}) {
    auto p=Bytes86("1| First\n2| LastKey");
    p.push_back(separator);
    const auto more=Bytes86("1| SecondKey\n2| More\n");
    p.insert(p.end(),more.begin(),more.end());
    auto tok=std::make_shared<model86::text::Tokenizer>();
    tok->pause=true;
    Views86 views(p,tok);
    bool early=views.ready() || views.tokens()!=0 || views.Find(Tokens{'x','x','x'},'y',4,15,false).match;
    tok->pause=false;
    views.Wait();
    Expect(!early && views.ready() && views.IsOf(p),"readiness");
    p[0]++;
    Expect(!views.IsOf(p),"same-size replacement");
    auto q=Bytes86("LastKe");
    Expect(!views.Find(Tokens(q.begin(),q.end()),'y',4,15,false).match,"separator");
    q=Bytes86("SecondKe");
    auto plain=views.Find(Tokens(q.begin(),q.end()),'y',4,15,false);
    auto json=views.Find(Tokens(q.begin(),q.end()),'y',4,15,true);
    Expect(plain.match==9 && !plain.json && plain.tokens.at(0)=='\n' &&
           json.match==9 && json.json && json.tokens.at(0)=='\\',"tie mode");
    tok->fail=true;
    Views86 failed(p,tok);
    failed.Wait();
    Expect(!failed.ready() && !failed.tokens(),"build failure");
  }
}

void ReplayView86(const Prompt86& prompt,const std::shared_ptr<Views86>& views,
                  int kind,const std::string& reply,bool enable) {
  NemoChonkSlot slot{enable ? views : nullptr};
  const auto data=Bytes86(reply);
  Session s{Tokens(prompt.begin(),prompt.end()),prompt.size()-1};
  int rows=0,rounds=0,heads=0,copies=0;
  auto lookup=[&](History h,int current,std::size_t least,std::size_t depth) {
    auto answer=WithViewCopy(Fast(h,current,least,depth),slot,h,current,least,depth,kind==1);
    if(enable) Compare86(answer.match,answer.tokens,kind==1);
    return answer;
  };
  std::size_t i=0;
  while(i<data.size()) {
    Engine e;
    e.capacity=262144;
    e.first=800; // intentionally unhelpful. Isolate direct copies.
    const auto budget=std::min<std::size_t>(16,data.size()-i-1);
    if(budget<4) break;
    Tokens target(data.begin()+i+1,data.begin()+i+1+budget);
    auto result=Step(s,e,data[i],unsigned(budget),nullptr,lookup,target);
    Expect(result && e.kept>0 && int(result->emitted.size())==e.kept &&
           std::equal(result->emitted.begin(),result->emitted.end(),target.begin()),"target mismatch");
    rows+=int(e.begun); heads+=e.heads; copies+=!e.heads; ++rounds;
    i+=e.kept;
    Expect(s.log.size()==prompt.size()+i && s.mtp+1==s.position(),"state drift");
  }
  Expect(i>=data.size()-4 && std::equal(s.log.begin()+prompt.size(),s.log.end(),data.begin()),"log drift");
  std::printf("kind=%d enabled=%d rounds=%d rows=%d heads=%d direct=%d emitted=%zu tail=%zu\n",
              kind,int(enable),rounds,rows,heads,copies,i,data.size()-1-i);
}

void Drain86() {
  // Wait() observes the end notification, which can slightly precede
  // destruction of the worker thread's last reference to the shared state.
  auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(5);
  while(live86.load() && std::chrono::steady_clock::now()<deadline) std::this_thread::yield();
  Expect(!live86.load(),"old index live");
}

int main(int argc,char** argv) try {
  Expect(argc==2,"trace");
  trace86.exceptions(std::ios::failbit|std::ios::badbit);
  trace86.open(argv[1]);
  Boundaries86();
  Drain86();
  std::string text,plain,json,edited;
  std::mt19937 rng(2664);
  while(text.size()<130000) {
    std::string tag;
    for(int j=0;j<25;++j) tag+=char('a'+rng()%26);
    text+="00012| "+tag+"(\"q\");\r\n";
    if(text.size()>128000) {
      plain+=tag+"(\"q\");\n";
      json+=tag+"(\\\"q\\\");\\n";
      edited+=tag.substr(0,18)+"_changed(\"q\");\n";
    }
  }
  auto p=Bytes86(text);
  p.resize(130000);
  std::size_t bytes;
  {
    auto v=std::make_shared<Views86>(p,std::make_shared<model86::text::Tokenizer>());
    v->Wait();
    Expect(v->ready() && v->tokens()>130000,"index");
    std::printf("prompt=%zu indexed=%zu\n",p.size(),v->tokens());
    std::vector<std::string> replies{plain,json,edited,std::string(800,'Z')};
    for(auto& text:replies) {
      auto q=Bytes86(text);
      Tokens hist;
      for(auto t:q) {
        for(bool json_mode:{false,true}) {
          for(int least:{4,8}) {
            auto a=v->Find(hist,t,least,15,json_mode);
            Compare86(a.match,a.tokens,a.json);
          }
        }
        hist.push_back(t);
      }
    }
    for(int k=0;k<4;++k)
      for(bool enabled:{false,true}) ReplayView86(p,v,k,replies[k],enabled);
    bytes=live86.load();
  }
  Drain86();
  trace86.close();
  std::printf("compared=%zu\n",ntrace86);
  std::printf("index_bytes=%zu\n",bytes);
  return 0;
} catch(const std::exception& e) {
  std::fprintf(stderr,"FAIL %s\n",e.what());
  return 1;
}
