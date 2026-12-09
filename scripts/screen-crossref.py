"""Title screen of complete proceedings registered with Crossref, for editions that DBLP has not indexed yet.
Each proceedings volume is enumerated by its exact container title and DOI prefix, screened with the same title
pattern as the other venue screens, and new matches are added with publisher metadata. Abstracts come from
Crossref when the publisher deposits them, otherwise from an arXiv version with the same title, otherwise from
OpenAlex's copy of the publisher abstract.
Usage: python3 scripts/screen-crossref.py [--write]   (dry run without --write)
"""
import argparse, collections, difflib, html, importlib.util, json, re, urllib.parse
from pathlib import Path
spec=importlib.util.spec_from_file_location('screen_venues',Path(__file__).with_name('screen-venues.py'));V=importlib.util.module_from_spec(spec);spec.loader.exec_module(V)
ROOT,TODAY=V.ROOT,V.TODAY
# venue, year, exact container title, Crossref filter that bounds the listing, minimum plausible size
PROCEEDINGS=[
 ('CIKM',2026,'Proceedings of the 35th ACM International Conference on Information and Knowledge Management','prefix:10.1145,type:proceedings-article,from-pub-date:2026-10-01,until-pub-date:2026-12-31',800),
 ('SDM',2026,'Proceedings of the 2026 SIAM International Conference on Data Mining (SDM)','prefix:10.1137,type:book-chapter,from-pub-date:2026-01-01,until-pub-date:2026-12-31',40),
]
def catalog(container,filters):
    """All works whose container title is exactly `container`, from a complete cursor walk over the filtered listing."""
    rows,cursor,seen=[],'*',0
    while True:
        q=urllib.parse.urlencode({'query.container-title':container,'filter':filters,'rows':1000,'cursor':cursor,'select':'DOI,title,container-title,author,published,abstract,type'})
        page=json.loads(V.fetch('https://api.crossref.org/works?'+q,pause=1.0))['message']
        rows+=[x for x in page['items'] if container in (x.get('container-title') or []) and x.get('title')];seen+=len(page['items'])
        if len(page['items'])<1000:break
        cursor=page['next-cursor']
    if seen<page['total-results']:raise SystemExit(f'Crossref listing for "{container}" stopped at {seen} of {page["total-results"]}; nothing written')
    return list({x['DOI'].lower():x for x in rows}.values())
def authors(x):return '; '.join(' '.join(filter(None,[a.get('given',''),a.get('family','')])) or a.get('name','') for a in x.get('author',[]))
def jats(s):return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',s or ''))).strip().removeprefix('Abstract ').strip()

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--write',action='store_true');args=ap.parse_args()
    lib=json.loads((ROOT/'data/library.json').read_text(encoding='utf-8'));cit=json.loads((ROOT/'data/citations.json').read_text(encoding='utf-8'))
    index={V.norm(p['title']):p for p in lib['papers']};keys=list(index);dois={(p.get('doi') or '').lower():p for p in lib['papers'] if p.get('doi')}
    records,coverage,near,present=[],[],[],[]
    for venue,year,container,filters,minimum in PROCEEDINGS:
        rows=catalog(container,filters)
        if len(rows)<minimum:raise SystemExit(f'{venue} {year}: only {len(rows)} works under "{container}"; nothing written')
        matches=[x for x in rows if V.PAT.search(V.clean(x['title'][0]))];added=0
        for x in matches:
            title=V.clean(x['title'][0]);n=V.norm(title);doi=x['DOI'].lower()
            if n in index or doi in dois:present.append((venue,year,title));continue
            close=difflib.get_close_matches(n,keys,n=1,cutoff=0.9)
            if close and index[close[0]]['venue'] in(venue,'') and (not index[close[0]]['year'] or abs(index[close[0]]['year']-year)<=1):
                near.append((venue,year,title,index[close[0]]['id'],index[close[0]]['title']));continue
            abstract,abs_ev,arxiv=jats(x.get('abstract')),'',''
            if abstract:abs_ev=f'https://doi.org/{x["DOI"]}；{TODAY} Crossref 出版元数据（出版社登记的摘要）'
            else:
                hit=V.arxiv_by_title(title)
                if hit:arxiv=hit['id'];abstract=hit['abstract'];abs_ev=f'https://arxiv.org/abs/{arxiv}；{TODAY} arXiv API（arXiv 版本摘要，题名一致）'
            url=f'https://doi.org/{x["DOI"]}';ev=f'{url}；{TODAY} Crossref 出版元数据（{container}）'
            p={'id':V.pid(title),'title':title,'year':year,'venue':venue,'authors':authors(x),'abstract':abstract,'ai_summary':'','tasks':'','methods':'','domains':'','data_types':'',
               'status':'正式来源已核验','acceptance':'正式会议与年份已核验','doi':x['DOI'],'arxiv':arxiv,'official_url':url,'main_url':url,'pdf_url':'','code_url':'','project_url':'',
               'source_urls':[url],'evidence':{'title':ev,'authors':ev,'venue':ev,'year':ev,'doi':ev,'official_url':ev},'stage':f'{TODAY} 官方论文集补查','conflicts':[],'verified_date':TODAY,
               'paper_notes':None,'abstract_gist':V.gist(abstract),'keywords':'','scope_status':''}
            if arxiv:p['evidence']['arxiv']=f'https://arxiv.org/abs/{arxiv}；{TODAY} arXiv API，题名一致'
            if abstract:p['evidence']['abstract']=abs_ev;p['evidence']['abstract_gist']=abs_ev.split('；')[0]+'；英文摘要原文摘句，未生成中文结论'
            records.append(p);index[n]=p;dois[doi]=p;added+=1
        q=urllib.parse.urlencode({'query.container-title':container,'filter':filters})
        coverage.append({'source_id':f'PROC-{venue}-{year}','venue':venue,'year':year,'phase':f'{TODAY} 出版社论文集题名检索（Crossref）','catalog_url':'https://api.crossref.org/works?'+q,'retrieved_date':TODAY,
                         'candidate_count':len(matches),'included_count':added,'status':'已完成目录核查','scope':'出版社在 Crossref 登记的完整论文集，按原题名任务词检索；不等于摘要语义穷尽','catalog_papers':len(rows)})
        print(f'{venue} {year}: {len(rows)} papers, {len(matches)} title matches, {added} new')
    found=V.openalex_abstracts([p['doi'].lower() for p in records if not p['abstract']])
    for p in records:
        if not p['abstract'] and p['doi'].lower() in found:
            text,work=found[p['doi'].lower()];e=f'{work}；{TODAY} OpenAlex（出版社摘要的索引副本，DOI {p["doi"]}）'
            p['abstract']=text;p['abstract_gist']=V.gist(text);p['evidence'].update(abstract=e,abstract_gist=work+'；英文摘要原文摘句，未生成中文结论')
        text=' '.join([p['title'],p['abstract']]);p.update(V.classify(text))
        p['scope_status']='直接主题信号' if re.search(V.SCOPE,text,re.I) else '主题边界待核对'
    ids={p['id'] for p in lib['papers']}
    for p in records:assert p['id'] not in ids,p['title'];ids.add(p['id'])
    summary={'catalogs':len(coverage),'title_matches':sum(c['candidate_count'] for c in coverage),'already_present':len(present),'near_duplicates':len(near),'added':len(records),
             'by_venue':dict(collections.Counter(p['venue'] for p in records)),'in_scope':sum(p['scope_status']=='直接主题信号' for p in records),'abstracts':sum(bool(p['abstract']) for p in records),'mode':'write' if args.write else 'dry-run'}
    print(json.dumps(summary,ensure_ascii=False,indent=1))
    (V.CACHE/'crossref-report.json').write_text(json.dumps({'summary':summary,'near':near,'present':present,'coverage':coverage},ensure_ascii=False,indent=1))
    if not args.write:return
    lib['papers'].extend(records)
    screened={(c['venue'],c['year']) for c in coverage}
    lib['coverage']=[c for c in lib['coverage'] if (c['venue'],c['year']) not in screened]+coverage
    for p in records:cit['records'][p['id']]={'cited_by_count':None,'status':'unmatched','source':'OpenAlex','note':f'Added {TODAY} after the citation snapshot; not queried yet'}
    cit['meta']['records']=len(lib['papers']);cit['meta']['unknown']=len(lib['papers'])-cit['meta']['matched']
    (ROOT/'data/library.json').write_text(json.dumps(lib,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    (ROOT/'data/citations.json').write_text(json.dumps(cit,ensure_ascii=False,indent=2),encoding='utf-8')
    print('written: data/library.json, data/citations.json')
if __name__=='__main__':main()
