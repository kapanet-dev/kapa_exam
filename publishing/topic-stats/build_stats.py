"""Build deterministic descriptive statistics from local HF Parquet exports."""
from collections import defaultdict
from pathlib import Path
import argparse
import hashlib
import html
import math
import statistics
import pyarrow.parquet as pq

BASE = Path(__file__).resolve().parent
SOURCE = BASE.parent / 'hf-exam'
EXPECTED = {1: {'accounting','appraisal_law','civil_law','economics','real_estate'}, 2: {'appraisal_practice','appraisal_theory','compensation_law'}}
CAVEAT = ('과거 시험의 기술통계이며 과거 출제 빈도는 미래 출제를 예측하지 않습니다. 주제 라벨은 검토된 편집 분류이며 공식 분류가 아닙니다.\n\n'
          'Descriptive statistics of past exams only; past frequency does not predict future questions. Topic labels are a reviewed editorial classification, not an official classification.')
DISCLAIMER = ('비공식 프로젝트이며 Q-Net(한국산업인력공단)·국토교통부·한국감정평가사협회와 무관합니다.\n\n'
              'Unofficial; not affiliated with Q-Net (HRD Korea), the Ministry of Land, Infrastructure and Transport (MOLIT), or the Korea Association of Property Appraisers.\n\n'
              '통계 산출물 라이선스 / Statistics output license: AGPL-3.0-only. 원자료에는 원자료의 조건이 적용됩니다 / Source material retains its own terms.')

def slope_se(xs, ys):
    n = len(xs)
    if n < 3: raise ValueError('at least three rounds required')
    xm, ym = statistics.mean(xs), statistics.mean(ys)
    ss = sum((x-xm)**2 for x in xs)
    if not ss: raise ValueError('rounds must differ')
    b = sum((x-xm)*(y-ym) for x,y in zip(xs,ys))/ss
    se = math.sqrt(sum((y-(ym+b*(x-xm)))**2 for x,y in zip(xs,ys))/(n-2)/ss)
    return b, se

def mdtable(headers, rows):
    esc = lambda v: str(v).replace('|', '\\|').replace('\n', ' ')
    return '\n'.join(['| '+' | '.join(map(esc, headers))+' |', '| '+' | '.join(['---']*len(headers))+' |'] + ['| '+' | '.join(map(esc,row))+' |' for row in rows])

def read(path): return pq.read_table(path).to_pylist()

def load(source, exam):
    base = source / f'output-{exam}st' if exam == 1 else source / 'output-2nd'
    files = {x: base/'data'/x/'train.parquet' for x in ('topic_stats','topic_stats_full','taxonomy')}
    raw = {k: read(v) for k,v in files.items()}
    # The two configs must agree exactly on their overlapping rounds.
    key = lambda r: (r['subject'],r['round'],r['area'],r['leaf'] or '')
    full = {key(r):r for r in raw['topic_stats_full']}
    short = {key(r):r for r in raw['topic_stats']}
    if len(full)!=len(raw['topic_stats_full']) or len(short)!=len(raw['topic_stats']): raise ValueError('duplicate stats key')
    if short != {k:v for k,v in full.items() if k[1]>=25}: raise ValueError('topic_stats overlap mismatch')
    tax = {r['id']:r for r in raw['taxonomy']}
    if len(tax)!=len(raw['taxonomy']): raise ValueError('duplicate taxonomy ID')
    if {r['subject'] for r in full.values()} != EXPECTED[exam]: raise ValueError('unexpected subject set')
    hashes = {k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in files.items()}
    return list(full.values()), tax, hashes

def subject_data(rows, tax, subject):
    rr = sorted({r['round'] for r in rows if r['subject']==subject})
    expected = list(range(27 if subject=='real_estate' else 19,38))
    if rr != expected: raise ValueError(f'incomplete rounds: {subject}')
    area, leaf = {}, {}
    for r in rows:
        if r['subject'] != subject: continue
        if r['count'] <= 0: raise ValueError('non-positive row')
        if r['leaf'] is None: area[r['area'],r['round']] = r
        else:
            t=tax.get(r['leaf'])
            if not t or t['subject']!=subject or t['area']!=r['area']: raise ValueError('taxonomy mismatch')
            leaf[r['leaf'],r['round']] = r
    areas=sorted({a for a,_ in area})
    for rnd in rr:
        total=sum(area.get((a,rnd),{}).get('count',0) for a in areas)
        if not total: raise ValueError('missing round')
        for a in areas:
            ar=area.get((a,rnd))
            subtotal=sum(v['count'] for (l,r),v in leaf.items() if r==rnd and tax[l]['area']==a)
            if subtotal != (ar['count'] if ar else 0): raise ValueError('area/leaf mismatch')
            if ar and not math.isclose(ar['share'], ar['count']/total,abs_tol=1e-12): raise ValueError('invalid share')
        for (l,r),v in leaf.items():
            if r==rnd and not math.isclose(v['share'],v['count']/total,abs_tol=1e-12): raise ValueError('invalid leaf share')
    return rr, areas, area, leaf

def name(tax, area):
    row=next(v for v in tax.values() if v['area']==area)
    p=row['path_ko'].split(' > ')
    return p[1]

def svg_open(w,h,title,desc):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title desc" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',f'<title id="title">{html.escape(title)}</title>',f'<desc id="desc">{html.escape(desc)}</desc>','<rect width="100%" height="100%" fill="white"/>','<g font-family="sans-serif" font-size="12" fill="#202830">']

def text(x,y,s,extra=''): return f'<text x="{x}" y="{y}" {extra}>{html.escape(str(s))}</text>'

def lines_svg(subject, rr, areas, area, tax):
    # Reserve a full 16 px per code point at 12 px text size plus axis space.
    left=max(240, 15 + 16*max(len(name(tax, a)) for a in areas) + 45)
    w=left+760; h=70+len(areas)*105; right=w-30; width=right-left
    a=svg_open(w,h,subject+' 영역별 회차 비중', '각 패널은 한 영역의 전체 문항 중 비중입니다. 세로축 0–100%, 가로축 회차. 값은 보고서 표와 기술통계 참조.')
    a += [text(15,24,subject+' — 영역별 회차 비중 (소형 패널)'),text(15,44,'세로축: 해당 회차 문항 중 비중 (%) · 가로축: 회차')]
    for i,ar in enumerate(areas):
        y=65+i*105; a += [text(15,y+40,name(tax,ar)),f'<line x1="{left}" y1="{y+70}" x2="{right}" y2="{y+70}" stroke="#88939a"/>',text(left-30,y+4,'100'),text(left-15,y+74,'0')]
        points=[]
        for j,r in enumerate(rr):
            x=left+width*j/(len(rr)-1); val=area.get((ar,r),{}).get('share',0)*100; yy=y+70-0.7*val
            points.append(f'{x:.2f},{yy:.2f}')
            a.append(f'<circle cx="{x:.2f}" cy="{yy:.2f}" r="3" fill="#0072b2"><title>{r}회 {html.escape(name(tax,ar))}: {val:.1f}%</title></circle>')
            a.append(text(f'{x:.2f}',y+88,r,'text-anchor="middle" font-size="10"'))
        a.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="#0072b2" stroke-width="2"/>')
    return '\n'.join(a+['</g></svg>',''])

def luminance(rgb):
    def linear(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return sum(w * linear(c) for w, c in zip((0.2126, 0.7152, 0.0722), rgb))


def cell_text_color(alpha):
    # Match the serialized opacity and composite the blue on white.
    alpha = float(f'{alpha:.3f}')
    background = [alpha*c + (1-alpha)*255 for c in (0, 114, 178)]
    lum = luminance(background)
    return '#000000' if (lum + 0.05) / 0.05 >= 1.05 / (lum + 0.05) else '#ffffff'


def heat_svg(subject,rr,top,leaf,tax):
    left=350; cell=30; topy=80; w=left+cell*len(rr)+20; h=topy+len(top)*25+40
    a=svg_open(w,h,subject+' 상위 말단 주제 회차별 출제 수', '셀의 숫자는 출제 문항 수입니다. 진한 파랑일수록 문항 수가 많으며 0은 흰색입니다. 가로축 회차, 세로축 주제.')
    a += [text(15,24,subject+' — 상위 말단 주제별 출제 수'),text(15,45,'세로축: 말단 주제 · 가로축: 회차 · 셀 숫자: 문항 수')]
    for j,r in enumerate(rr): a.append(text(left+j*cell+cell/2,70,r,'text-anchor="middle"'))
    maxv=max((v['count'] for v in leaf.values()),default=1)
    for i,l in enumerate(top):
        y=topy+i*25; a.append(text(left-8,y+16,tax[l]['label_ko'],'text-anchor="end"'))
        for j,r in enumerate(rr):
            n=leaf.get((l,r),{}).get('count',0); alpha=0.12+0.78*n/maxv if n else 0
            x=left+j*cell; a.append(f'<rect x="{x}" y="{y}" width="{cell-2}" height="23" fill="#0072b2" fill-opacity="{alpha:.3f}" stroke="#b3c1c8"><title>{html.escape(tax[l]["label_ko"])} {r}회: {n}문항</title></rect>')
            a.append(text(x+(cell-2)/2,y+16,n,f'text-anchor="middle" fill="{cell_text_color(alpha)}"'))
    return '\n'.join(a+['</g></svg>',''])

def build(source, out):
    out.mkdir(parents=True,exist_ok=True)
    report=['# 시험 과목별 주제 통계','',DISCLAIMER,'',CAVEAT,'','## 방법','', '원문 문항별 대표 세부 주제만 집계합니다. 1차는 문항, 2차는 대문항 단위이며 소문항·배점은 세지 않습니다. 비중은 해당 과목·회차의 총 문항 수를 분모로 합니다. 누락 행은 검증된 회차 내 해당 영역/주제의 0건입니다. 1차 부동산학은 27–37회, 나머지는 19–37회입니다. 최근 5회는 33–37회이며 전체 평균에 포함됩니다.', '', '영역 기울기는 회차에 대한 비중의 OLS 선형 기울기(퍼센트포인트/회차), 표준오차는 잔차 제곱합/(n−2) 기반입니다. 독립·등분산 잔차를 가정한 기술적 지표이며 예측·인과관계가 아닙니다. 출현율은 1건 이상 출제된 회차 수 / 관찰 회차 수입니다. 상위 25개는 총 문항 수 내림차순, 동률은 ID순입니다.','']
    for exam in (1,2):
        rows,tax,hashes=load(source,exam)
        report += [f'## {exam}차 시험','', '입력 SHA-256: '+ '; '.join(f'`{k}` `{v}`' for k,v in sorted(hashes.items())), '']
        for subj in sorted(EXPECTED[exam]):
            rr,areas,area,leaf=subject_data(rows,tax,subj)
            sample=next(t for t in tax.values() if t['subject']==subj)
            label=sample['path_ko'].split(' > ')[0]
            top=sorted({l for l,_ in leaf},key=lambda l:(-sum(v['count'] for (ll,_),v in leaf.items() if ll==l),l))[:25]
            chart=f'{exam}-{subj}-areas.svg'; heat=f'{exam}-{subj}-heatmap.svg'
            (out/chart).write_text(lines_svg(label,rr,areas,area,tax),encoding='utf-8',newline='\n')
            (out/heat).write_text(heat_svg(label,rr,top,leaf,tax),encoding='utf-8',newline='\n')
            report += [f'### {label} (`{subj}`)','',f'![{label} 영역별 회차 비중]({chart})','',f'![{label} 상위 주제 히트맵]({heat})','','#### 영역별 회차 문항 수','',mdtable(['영역']+[str(r)+'회' for r in rr],[[name(tax,a)]+[area.get((a,r),{}).get('count',0) for r in rr] for a in areas]),'','#### 영역별 기술통계','']
            trend=[]
            for a in areas:
                ys=[area.get((a,r),{}).get('share',0)*100 for r in rr]; b,se=slope_se(rr,ys)
                trend.append([name(tax,a),f'{statistics.mean(ys):.2f}%',f'{statistics.mean(ys[-5:]):.2f}%',f'{b:.3f}',f'{se:.3f}'])
            report += [mdtable(['영역','전체 평균 비중','최근 5회 평균 비중','기울기 (%p/회)','기울기 표준오차'],trend),'','#### 상위 말단 주제','',mdtable(['영역','말단 주제','총 문항','출현 회차 / 전체','출현율'],[[name(tax,tax[l]['area']),tax[l]['label_ko'],sum(v['count'] for (ll,_),v in leaf.items() if ll==l),f'{sum((l,r) in leaf for r in rr)}/{len(rr)}',f'{sum((l,r) in leaf for r in rr)/len(rr)*100:.1f}%'] for l in top]),'']
    (out/'REPORT.md').write_text('\n'.join(report)+'\n',encoding='utf-8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--source',type=Path,default=SOURCE); p.add_argument('--out',type=Path,default=BASE/'out'); args=p.parse_args(); build(args.source,args.out)
