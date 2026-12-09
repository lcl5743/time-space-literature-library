"""Check records against official proceedings and publisher metadata, and record the result in the library.

1. Official proceedings listings, matched by exact normalized title: NeurIPS (papers.nips.cc), ICLR (proceedings.iclr.cc),
   ICML (PMLR), CVPR/ICCV (CVF Open Access) and ECCV (ECVA).
2. Crossref metadata for records with a DOI: the title must agree and the container or event must name the venue.
3. Crossref title search for records without a DOI in venues whose publisher registers DOIs.

A record is upgraded to "formal source verified" only when title, venue and year all agree. When the source names a
different conference year (for example an ECCV 2024 paper published in a 2025 LNCS volume), the year is corrected and
the change is written to the record's conflicts. Disagreeing titles are reported, never changed.
Usage: python3 scripts/verify-records.py [--write]   (dry run without --write; report in cache/venues/verify-report.json)
"""
import argparse, collections, difflib, html, importlib.util, json, re, urllib.parse
from pathlib import Path
spec=importlib.util.spec_from_file_location('screen_venues',Path(__file__).with_name('screen-venues.py'));V=importlib.util.module_from_spec(spec);spec.loader.exec_module(V)
ROOT,TODAY,norm,clean=V.ROOT,V.TODAY,V.norm,V.clean
UPGRADABLE={'待核验','书目部分核验','书目部分核验；展示已核验'}
FORMAL=('正式来源已核验','正式会议与年份已核验')
# Words that the container title or event name must contain for each venue.
VENUE_RE={'AAAI':r'AAAI','IJCAI':r'Joint Conference on Artificial Intelligence|IJCAI','KDD':r'\bKDD\b|SIGKDD|Knowledge Discovery (?:and|&) Data Mining','WWW':r'Web Conference|\bWWW\b|World Wide Web Conference',
 'CIKM':r'CIKM|Information and Knowledge Management','SIGMOD':r'Management of Data|SIGMOD','ICDE':r'International Conference on Data Engineering|\bICDE\b','VLDB':r'VLDB','SDM':r'SIAM International Conference on Data Mining',
 'ECCV':r'ECCV','ICCV':r'ICCV|International Conference on Computer Vision','CVPR':r'CVPR|Computer Vision and Pattern Recognition','NeurIPS':r'Neural Information Processing Systems','ICML':r'International Conference on Machine Learning|ICML',
 'ICDM':r'\bICDM\b|IEEE International Conference on Data Mining','SIGIR':r'SIGIR|Research and Development in Information Retrieval','WSDM':r'WSDM|Web Search and Data Mining','RecSys':r'Recommender Systems|RecSys',
 'ACM MM':r'ACM International Conference on Multimedia(?! Retrieval)|\bMM \'\d{2}','ECML PKDD':r'Machine Learning and Knowledge Discovery in Databases|ECML','ACL':r'Annual Meeting of the Association for Computational Linguistics|Findings of the Association for Computational Linguistics: ACL','EMNLP':r'Empirical Methods in Natural Language Processing|Findings of the Association for Computational Linguistics: EMNLP',
 'SIGSPATIAL':r'SIGSPATIAL|Advances in Geographic Information Systems','EDBT':r'Extending Database Technology|EDBT','TKDE':r'Transactions on Knowledge and Data Engineering'}
PREFIX={'AAAI':'10.1609','KDD':'10.1145','WWW':'10.1145','CIKM':'10.1145','SIGMOD':'10.1145','SIGIR':'10.1145','WSDM':'10.1145','RecSys':'10.1145','ACM MM':'10.1145','SIGSPATIAL':'10.1145',
 'ICDE':'10.1109','ICDM':'10.1109','SDM':'10.1137','ECML PKDD':'10.1007','ECCV':'10.1007','VLDB':'10.14778','IJCAI':'10.24963','ACL':'10.18653','EMNLP':'10.18653'}
# Venues whose container title, event or volume states the conference year; elsewhere the publication year is compared.
def conference_year(venue,m):
    text=' '.join((m.get('container-title') or [])+[(m.get('event') or {}).get('name','')])
    if venue=='AAAI' and str(m.get('volume','')).isdigit():return int(m['volume'])+1986
    if venue in('KDD','CIKM','WWW','SIGIR','WSDM','RecSys','ACM MM','SIGSPATIAL'):
        e=re.search(r"'(\d{2})\b",(m.get('event') or {}).get('name',''))
        if e:return 2000+int(e.group(1))
    if venue=='IJCAI':
        e=re.search(r'ijcai\.(\d{4})',m.get('DOI',''),re.I)
        if e:return int(e.group(1))
    if venue in('ACL','EMNLP'):
        e=re.search(r'/(?:v1/)?(\d{4})\.',m.get('DOI',''))
        if e:return int(e.group(1))
    if venue in('ECCV','ICDE','SDM','ICDM','ECML PKDD','WWW'):
        e=re.search(r'\b(20\d{2})\b',text)
        if e:return int(e.group(1))
    return None
def published_year(m):
    for k in('published-print','published','issued','published-online'):
        d=(m.get(k) or {}).get('date-parts',[[None]])[0][0]
        if d:return d
def same_title(a,b):
    # PVLDB listings append the paper category, e.g. "(Flavor: Foundations and Algorithms Papers)" or "[Experiment, Analysis and Benchmark]".
    strip=lambda t:re.sub(r'\s*(\(Flavor:[^)]*\)|\[(?:Experiment|Vision|Industry|Scalable Data Science|Regular)[^\]]*\])\s*$','',t or '',flags=re.I)
    a,b=norm(strip(a)),norm(strip(b));return a==b or (min(len(a),len(b))>30 and difflib.SequenceMatcher(None,a,b).ratio()>=0.95)
def titles(m):
    """Crossref splits many ACM titles into title and subtitle: accept either part or both together."""
    t,sub=clean((m.get('title') or [''])[0]),clean((m.get('subtitle') or [''])[0])
    return [x for x in (t,f'{t}: {sub}' if sub else '',sub) if x]
SELECT='DOI,title,subtitle,container-title,event,published,published-print,published-online,issued,volume,type'

# ---- official listings ----
def listing_neurips():
    out={}
    for y in range(2010,2027):
        page=V.fetch(f'https://papers.nips.cc/paper_files/paper/{y}',pause=1.0)
        for href,title in re.findall(r'<a title="paper title" href="(/paper_files/paper/\d{4}/hash/[^"]+)">(.*?)</a>',page):
            if 'Abstract-Conference' in href or 'Abstract.html' in href:out.setdefault(('NeurIPS',y),{})[norm(clean(title))]='https://papers.nips.cc'+href
    return out
def listing_iclr():
    out={}
    for y in range(2013,2027):
        page=V.fetch(f'https://proceedings.iclr.cc/paper_files/paper/{y}',pause=1.0)
        for href,title in re.findall(r'<a title="paper title" href="(/paper_files/paper/\d{4}/hash/[^"]+)">(.*?)</a>',page):
            out.setdefault(('ICLR',y),{})[norm(clean(title))]='https://proceedings.iclr.cc'+href
    return out
def listing_icml():
    out={};index=V.fetch('https://proceedings.mlr.press/')
    for vol,label in re.findall(r'<a href="(v\d+)/?">\s*<b>Volume \d+</b>\s*</a>\s*(.*?)</li>',index,re.S):
        m=re.fullmatch(r'(?:Proceedings of )?ICML (\d{4})(?: Proceedings)?',clean(label))
        if m:
            for r in V.pmlr_list(f'https://proceedings.mlr.press/{vol}/'):out.setdefault(('ICML',int(m.group(1))),{})[norm(r['title'])]=r['url'] or f'https://proceedings.mlr.press/{vol}/'
    return out
def listing_cvf():
    out={}
    for conf,years in(('CVPR',range(2013,2027)),('ICCV',range(2013,2026,2))):
        for y in years:
            # 2021 onwards: one page with ?day=all; 2018-2020: one page per conference day; earlier: the index itself.
            index=V.fetch(f'https://openaccess.thecvf.com/{conf}{y}'+('?day=all' if y>=2021 else ''),pause=1.5)
            days=sorted(set(re.findall(r'href="({0}{1}\.py\?day=[0-9-]+)"'.format(conf,y),index)))
            for page in [V.fetch('https://openaccess.thecvf.com/'+d,pause=1.5) for d in days] or [index]:
                for href,title in re.findall(r'<dt class="ptitle"><br><a href="([^"]+)">(.*?)</a>',page):
                    out.setdefault((conf,y),{})[norm(clean(title))]='https://openaccess.thecvf.com/'+href.lstrip('/')
    return out
def listing_ecva():
    out={};page=V.fetch('https://www.ecva.net/papers.php')
    for href,y,title in re.findall(r'<a href=[\'"]?(papers/eccv_(\d{4})/papers_ECCV/html/[^>\s\'"]+)[\'"]?>\s*(.*?)</a>',page,re.S):
        out.setdefault(('ECCV',int(y)),{})[norm(clean(title))]='https://www.ecva.net/'+href
    return out
LISTINGS=[('NeurIPS','https://papers.nips.cc/',listing_neurips),('ICLR','https://proceedings.iclr.cc/',listing_iclr),('ICML','https://proceedings.mlr.press/',listing_icml),
          ('CVPR/ICCV','https://openaccess.thecvf.com/',listing_cvf),('ECCV','https://www.ecva.net/papers.php',listing_ecva)]

def crossref_batch(dois):
    out={}
    for i in range(0,len(dois),50):
        q=urllib.parse.urlencode({'filter':','.join('doi:'+d for d in dois[i:i+50]),'rows':100,'select':SELECT})
        for m in json.loads(V.fetch('https://api.crossref.org/works?'+q,pause=0.5) or '{"message":{"items":[]}}')['message']['items']:out[m['DOI'].lower()]=m
    return out
def crossref_title(title,prefix):
    q=urllib.parse.urlencode({'query.bibliographic':title,'filter':f'prefix:{prefix}','rows':5,'select':SELECT})
    for m in json.loads(V.fetch('https://api.crossref.org/works?'+q,pause=0.4) or '{"message":{"items":[]}}')['message']['items']:
        if any(norm(t)==norm(title) for t in titles(m)):return m

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--write',action='store_true');ap.add_argument('--skip-title-search',action='store_true');args=ap.parse_args()
    lib=json.loads((ROOT/'data/library.json').read_text(encoding='utf-8'));papers=lib['papers']
    report=collections.defaultdict(list);done=set()
    def upgrade(p,source,url,how,year=None):
        if p['status'] not in UPGRADABLE:
            if year and year!=p['year']:report['year_conflict_unchanged'].append((p['id'],p['venue'],p['year'],year,url))
            else:report['confirmed'].append((p['id'],p['venue'],p['year'],source))
            done.add(p['id']);return
        if year and year!=p['year']:
            p['conflicts'].append(f'{TODAY}：原记录年份 {p["year"]}；{how}标明会议年份为 {year}（{url}），已更正');report['year_corrected'].append((p['id'],p['venue'],p['year'],year,p['title']));p['year']=year
        ev=f'{url}；{TODAY} {how}'
        p['evidence'].update(venue=ev,year=ev)
        if not p.get('official_url'):p['official_url']=url;p['evidence']['official_url']=ev
        p['status'],p['acceptance']=FORMAL;p['verified_date']=TODAY;report['upgraded'].append((p['id'],p['venue'],p['year'],source))
        done.add(p['id'])
    # Submissions under review are never upgraded.
    done.update(p['id'] for p in papers if p.get('acceptance')=='投稿/抢先清单；未确认录用')
    # 1. Official proceedings listings.
    for label,root,build in LISTINGS:
        lists=build();venues={v for v,_ in lists}
        print(f'{label}: {len(lists)} proceedings, {sum(len(x) for x in lists.values())} papers',flush=True)
        for p in papers:
            if p['venue'] not in venues or p['id'] in done or not p.get('year'):continue
            n=norm(p['title']);own=lists.get((p['venue'],p['year']),{})
            if n in own:upgrade(p,label,own[n],'官方论文集目录（题名一致）');continue
            other=[y for (v,y),d in lists.items() if v==p['venue'] and y!=p['year'] and n in d and abs(y-p['year'])<=1]
            # Correct the year only when the record's own year has a listing without it, or the venue is not held that year.
            if len(other)==1 and ((p['venue'],p['year']) in lists or p['venue'] in('ECCV','ICCV')):
                upgrade(p,label,lists[(p['venue'],other[0])][n],'官方论文集目录（题名一致）',other[0])
    # 2. Crossref metadata for records with a DOI.
    todo=[p for p in papers if p['id'] not in done and p.get('doi') and p['venue'] in VENUE_RE and p['status'] in UPGRADABLE|{'正式来源已核验'}]
    meta=crossref_batch(sorted({p['doi'].lower() for p in todo}))
    print(f'Crossref: {len(meta)} of {len(todo)} DOIs resolved',flush=True)
    def check(p,m,how):
        """Compare one Crossref record with the library record; returns False when the titles disagree."""
        container=' '.join((m.get('container-title') or [])+[(m.get('event') or {}).get('name','')])
        if not any(same_title(p['title'],t) for t in titles(m)):return False
        if not re.search(VENUE_RE[p['venue']],container,re.I):
            other=[v for v,rx in VENUE_RE.items() if v!=p['venue'] and re.search(rx,container,re.I)]
            # A record taken from a third-party list may carry the wrong venue: when the record's own DOI names exactly one other tracked venue, correct it.
            if how=='doi' and len(other)==1 and p['status'] in UPGRADABLE:
                p['conflicts'].append(f'{TODAY}：原记录会议为 {p["venue"]}；Crossref 出版元数据（https://doi.org/{m["DOI"]}）显示该文收录于 {container.strip()}，会议改为 {other[0]}')
                report['venue_corrected'].append((p['id'],p['venue'],other[0],p['year'],m['DOI'],p['title']));p['venue']=other[0]
            else:report['venue_mismatch'].append((p['id'],p['venue'],p['year'],m['DOI'],container));return True
        cy,py=conference_year(p['venue'],m),published_year(m)
        url=f'https://doi.org/{m["DOI"]}';label=f'Crossref 出版元数据（{container.strip()}）'
        if cy:
            if cy==p['year'] or abs(cy-p['year'])==1:upgrade(p,'Crossref',url,label,cy)
            else:report['year_mismatch'].append((p['id'],p['venue'],p['year'],cy,m['DOI']))
        elif py and abs(py-p['year'])<=1:upgrade(p,'Crossref',url,label+(f'；出版年份 {py}' if py!=p['year'] else ''))
        else:report['year_mismatch'].append((p['id'],p['venue'],p['year'],py,m['DOI']))
        return True
    def repair_doi(p,old,why):
        """Look for the record's own DOI by exact title; replace a DOI that does not resolve or belongs to another paper."""
        m=crossref_title(p['title'],PREFIX[p['venue']]) if p['venue'] in PREFIX else None
        if not m or m['DOI'].lower()==old.lower():return None
        p['conflicts'].append(f'{TODAY}：原 DOI {old} {why}；Crossref 题名检索得到 {m["DOI"]}（题名完全一致），已更正')
        ev=f'https://doi.org/{m["DOI"]}；{TODAY} Crossref 题名检索（题名完全一致）'
        if p.get('main_url','').lower().endswith(old.lower()):p['main_url']=f'https://doi.org/{m["DOI"]}';p['evidence']['main_url']=ev
        if p.get('official_url','').lower().endswith(old.lower()):p['official_url']=f'https://doi.org/{m["DOI"]}';p['evidence']['official_url']=ev
        p['doi']=m['DOI'];p['evidence']['doi']=ev;report['doi_corrected'].append((p['id'],p['venue'],p['year'],old,m['DOI'],p['title']))
        return m
    for p in todo:
        m=meta.get(p['doi'].lower())
        if m and check(p,m,'doi')!=False:continue
        old=p['doi'];fixed=repair_doi(p,old,'在 Crossref 无法解析' if not m else f'指向另一篇论文（{titles(m)[0]}）')
        if fixed:check(p,fixed,'title')
        elif not m:report['doi_unresolved'].append((p['id'],p['venue'],p['year'],old))
        else:report['title_mismatch'].append((p['id'],p['venue'],p['year'],old,p['title'],titles(m)[1 if len(titles(m))>1 else 0]))
    # 3. Crossref title search for records without a DOI.
    if not args.skip_title_search:
        rest=[p for p in papers if p['id'] not in done and not p.get('doi') and p['venue'] in PREFIX and p['status'] in UPGRADABLE and p.get('year')]
        print(f'Title search: {len(rest)} records',flush=True)
        for i,p in enumerate(rest):
            m=crossref_title(p['title'],PREFIX[p['venue']])
            if not m:report['not_found'].append((p['id'],p['venue'],p['year']));continue
            before=p['id'] in done
            if check(p,m,'title')==False:continue
            if p['id'] in done and not before:
                p['doi']=m['DOI'];p['evidence']['doi']=f'https://doi.org/{m["DOI"]}；{TODAY} Crossref 题名检索（题名完全一致）'
                if not p.get('main_url'):p['main_url']=f'https://doi.org/{m["DOI"]}'
                report['doi_added'].append((p['id'],p['venue'],p['year'],m['DOI']))
            if i%100==99:print(f'  {i+1}/{len(rest)}',flush=True)
    summary={k:len(v) for k,v in report.items()};summary['by_venue_upgraded']=dict(collections.Counter(x[1] for x in report['upgraded']).most_common());summary['mode']='write' if args.write else 'dry-run'
    print(json.dumps(summary,ensure_ascii=False,indent=1))
    (V.CACHE/'verify-report.json').write_text(json.dumps({'summary':summary,**report},ensure_ascii=False,indent=1))
    if args.write:(ROOT/'data/library.json').write_text(json.dumps(lib,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8');print('written: data/library.json')
if __name__=='__main__':main()
