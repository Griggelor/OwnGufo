// Compare the real auxiliary index and real lookup on synthetic byte tokens.
#include <cassert>
#include <cstdio>
#include <src/runtime/speculative/numbered_lines.hpp>
#include <src/runtime/speculative/prompt_lookup.hpp>

using Index=gufo::speculative::PromptLookup<>;
int main() {
  std::string windows,lf,answer;
  for(unsigned i=0;i<1000;++i){
    const char* sep[]={"| ",": ","\t","\xE2\x86\x92"};
    std::string line="    value_"+std::to_string(i)+" = ";
    line.resize(126,'x');
    for(unsigned n=i,k=0;k<3;++k,n/=26) line+=char('A'+n%26);
    assert(line.size()==129);
    const auto shown=std::to_string(i+1)+sep[i%4]+line;
    windows+=shown+"\r\n"; lf+=shown+"\n";
    answer+=line+"\n";
  }
  std::vector<int> reference(answer.begin(),answer.end());
  assert(reference.size()==130000);
  for(bool crlf:{false,true}){
    auto blocks=gufo::speculative::StripNumberedLines(crlf?windows:lf);
    assert(blocks.size()==1);
    std::vector<int> src(blocks[0].begin(),blocks[0].end());
    Index index; index.Extend(src);
    unsigned found=0, exact=0;
    for(size_t n=129;n+7<reference.size();n+=130){
      auto committed=std::span<const int>(reference).first(n);
      auto hit=index.FindIn(src,committed,{},Index::kMinMatch,[](size_t){return true;});
      if(hit.length<Index::kMinMatch) continue;
      ++found;
      assert(hit.start+7<=src.size());
      if(std::equal(src.begin()+hit.start,src.begin()+hit.start+7,reference.begin()+n))++exact;
      auto blocked=index.FindIn(src,committed,{},Index::kMinMatch,[](size_t){return false;});
      assert(!blocked.length);
    }
    assert(found==999 && exact==((!crlf||FIXED)?999u:0u));
    std::printf("fixed=%d crlf=%d indexed=%zu found=%u exact7=%u\n", FIXED,crlf,src.size(),found,exact);
  }
}
