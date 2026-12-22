"""Run with: streamlit run evaluation/dashboard.py --server.address 127.0.0.1"""
import json
import sys
from pathlib import Path

# Streamlit executes this file as a script, so ensure package imports work.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from evaluation.loader import load_experiment
from evaluation.comparator import analyze, compare, flatten
from evaluation.metrics import inspect_triples, FIELDS
from evaluation.source_metrics import cross_source, reachable

st.set_page_config(page_title='GDDC Experiment Analyzer',page_icon='📊',layout='wide')


def table(rows):
    if not rows:
        st.info('표시할 데이터 없음 (N/A)'); return
    frame=pd.DataFrame(rows)
    st.dataframe(frame,hide_index=True,use_container_width=True)


def scalar_table(reports, group):
    rows=[]
    for r in reports:
        row={'experiment':r['label']}
        for k,v in r[group].items():
            row[k]=json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v
        rows.append(row)
    frame=pd.DataFrame(rows).set_index('experiment').T
    # A transposed mixed-dtype table should have uniform strings for Arrow.
    st.dataframe(frame.map(lambda x:'N/A' if x is None or (isinstance(x,float) and np.isnan(x)) else str(round(x,4)) if isinstance(x,float) else str(x)),use_container_width=True)


def bars(reports,group,keys,title,percent=False):
    rows=[]
    for r in reports:
        for k in keys:
            v=r[group].get(k)
            if isinstance(v,(int,float)) and not isinstance(v,bool): rows.append({'experiment':r['label'],'metric':k,'value':v*100 if percent else v})
    if rows:
        fig=px.bar(pd.DataFrame(rows),x='metric',y='value',color='experiment',barmode='group',title=title,labels={'value':'%' if percent else 'value'})
        st.plotly_chart(fig,use_container_width=True)
    else: st.info(f'{title}: N/A')


def select_record(label, records, key):
    return records[st.selectbox(label,range(len(records)),format_func=lambda i:records[i].label,key=key)]


def source_name_map(record):
    from evaluation.source_metrics import source_label
    return {u['source_id']:source_label(u) for u in record.sources}


@st.cache_data(show_spinner=False)
def analyze_file(raw, filename, prefix, threshold):
    records=load_experiment(raw,filename=filename,prefix=prefix)
    return records,[analyze(r,threshold) for r in records]


def main():
    st.title('GDDC Experiment Analyzer')
    st.caption('Knowledge Extraction · Source Coverage · Graph Connectivity | Local / Offline')


    with st.sidebar:
        st.header('Experiments')
        uploads=st.file_uploader('experiment.json 파일 선택',type=['json'],accept_multiple_files=True)
        threshold=st.number_input('길이 경고 기준 (문자 이상)',min_value=0,max_value=10000,value=40,step=5)
        st.caption('원문 및 로그는 로컬에서 분석합니다. LLM API를 호출하지 않습니다.')
    if not uploads:
        st.info('왼쪽에서 하나 이상의 GDDC experiment.json 파일을 선택하세요.'); return
    
    records=[]; reports=[]
    for i,f in enumerate(uploads,1):
        try:
            rr,aa=analyze_file(f.getvalue(),f.name,f'[{i}] {f.name}',threshold)
            records.extend(rr); reports.extend(aa)
        except (ValueError,TypeError,KeyError,UnicodeError) as exc:
            st.error(f'[{i}] {f.name}: {exc}')
    if not records: return

    with st.sidebar:
        selected=st.multiselect('비교할 실험 / 개정본',range(len(records)),default=list(range(len(records))),format_func=lambda i:records[i].label)
    if not selected:
        st.info('비교할 실험을 선택하세요.'); return
    records=[records[i] for i in selected]; reports=[reports[i] for i in selected]
    labels=[r.label for r in records]
    hashes=[r['overview']['document_hash'] for r in reports]
    if len(reports)>1 and (any(h is None for h in hashes) or len(set(hashes))>1):
        st.warning('원문 해시가 다르거나 누락되었습니다. 모델/프롬프트만 바꾼 통제 실험으로 해석하지 마세요. 조항 비교는 동일한 원문과 SourceUnit 구성에서만 제공됩니다.')


    with st.expander('로그 경고 및 지표 일치 여부'):
        for r in reports:
            st.write(r['label'])
            for w in r['warnings']: st.warning(w)
            if not r['warnings']: st.write('경고 없음')

    overview,extraction,structure,coverage,graph,cross,inspector,comparison=st.tabs(['Overview','Extraction','Structure','Coverage','Graph','Cross-source','Inspector','Comparison'])    
    with overview:
        st.subheader('Experiment Overview')
        scalar_table(reports,'overview')
        bars(reports,'overview',['input_tokens','output_tokens'],'Token usage')
        bars(reports,'overview',['llm_time_sec','run_time_sec'],'Time (seconds)')
        bars(reports,'overview',['tokens_per_triple'],'Output tokens / valid triple')
        bars(reports,'overview',['time_per_triple'],'LLM seconds / valid triple')
        st.caption('Run time은 실험 전체 시간입니다. 다중 문서 로그에서는 개정본별로 같은 값이 표시됩니다. 토크나이저와 실행 환경 차이에 유의하세요.')
        record=select_record('프롬프트 / 스키마 확인',records,'overview_record')
        for i,c in enumerate(record.calls,1):
            with st.expander(f"Call {i} · {c.get('stage','unknown')} · {c.get('model','unknown')}"):
                st.code(c.get('prompt') or 'N/A',language='text')
                if c.get('schema') is not None: st.json(c['schema'])
    
    with extraction:
        st.subheader('Extraction Statistics')
        scalar_table(reports,'extraction')
        bars(reports,'extraction',['raw_triples','valid_triples','invalid_triples','duplicate_triples'],'Triple counts')
        bars(reports,'extraction',['unique_entities','unique_subjects','unique_objects','unique_predicates','unique_spo'],'Unique counts')
        bars(reports,'extraction',['validation_pass_rate','retained_ratio','predicate_uniqueness'],'Ratios',percent=True)
        st.caption('검증 통과율=(raw−invalid)/raw, 보존율=valid/raw. 의미적 정확도가 아닌 구조적 검증 통계입니다.')
    
    with structure:
        st.subheader('Triple Structure')
        rows=[{'experiment':r['label'],'field':f,**{k:v for k,v in r['structure'][f].items() if k not in ('lengths','frequency')}} for r in reports for f in r['structure']]
        table(rows)
        if rows:
            df=pd.DataFrame(rows)
            if df['mean'].notna().any(): st.plotly_chart(px.bar(df,x='field',y='mean',color='experiment',barmode='group',title='Mean SPO length (characters)'),use_container_width=True)
        field=st.radio('분석할 필드',FIELDS,horizontal=True,key='structure_field')
        lengths=[{'experiment':r['label'],'length':n} for r in reports for n in r['structure'].get(field,{}).get('lengths',[])]
        if lengths:
            df=pd.DataFrame(lengths)
            st.plotly_chart(px.box(df,x='experiment',y='length',points='outliers',title=f'{field} length distribution'),use_container_width=True)
            bin_width=st.number_input('Histogram bin width',min_value=1,max_value=100,value=10,key='bin')
            # Shared bins and percentage normalization allow comparison across sample sizes.
            edges=np.arange(0,max(df.length)+bin_width+1,bin_width)
            hist=[]
            for name,sub in df.groupby('experiment',sort=False):
                counts,_=np.histogram(sub.length,bins=edges)
                hist.extend({'experiment':name,'range':f'{edges[j]}–{edges[j+1]-1}','percent':100*v/len(sub)} for j,v in enumerate(counts))
            st.plotly_chart(px.bar(pd.DataFrame(hist),x='range',y='percent',color='experiment',barmode='group',title=f'{field} length histogram (%)'),use_container_width=True)
        r=select_record('등장 빈도 확인',records,'freq_record'); a=reports[records.index(r)]
        freq=a['structure'].get(field,{}).get('frequency',{})
        table([{'text':k,'count':v} for k,v in list(freq.items())[:30]])
        st.caption('문자 수는 Python len 기준(공백 포함), 표준편차는 모집단 기준. 길이 경고는 오류 판정이 아닙니다.')
    
    with coverage:
        st.subheader('Source Coverage')
        scalar_table(reports,'coverage')
        sections=sorted({k for r in reports for k in r['coverage'] if k.endswith('_coverage')})
        bars(reports,'coverage',['source_coverage']+[k for k in sections if k!='source_coverage'],'Coverage (%)',percent=True)
        source_hashes=[r['overview'].get('source_units_hash') for r in reports]
        if all(h is not None for h in hashes+source_hashes) and len(set(hashes))==1 and len(set(source_hashes))==1:
            rows=[{'experiment':r['label'],**s} for r in reports for s in r['sources']]
            if rows:
                df=pd.DataFrame(rows)
                df['source_display']=df['label']+' ['+df['source_id']+']'
                st.plotly_chart(px.bar(df,x='source_display',y='triple_count',color='experiment',barmode='group',title='Triples per SourceUnit'),use_container_width=True)
        elif len(reports)>1:
            st.info('원문 또는 SourceUnit 구성이 달라 조항별 합동 차트를 생략합니다. 개별 실험의 상세 표를 확인하세요.')
        r=select_record('SourceUnit 상세 확인',records,'coverage_record'); a=reports[records.index(r)]
        if a['sources']:
            df=pd.DataFrame(a['sources']); st.plotly_chart(px.bar(df,x='label',y='extraction_density',title='Extraction density (triples / 1,000 chars)',hover_data=['source_id']),use_container_width=True)
            only=st.checkbox('연결되지 않은 SourceUnit만 보기')
            table([s for s in a['sources'] if not only or not s['covered']])
            options=[s['source_id'] for s in a['sources'] if not only or not s['covered']]
            if options:
                names=source_name_map(r); sid=st.selectbox('원문 확인',options,format_func=lambda s:names.get(s,s),key='coverage_source')
                unit=next(u for u in r.sources if u['source_id']==sid); st.code(unit.get('text') or 'N/A',language='text'); st.json(unit.get('metadata') or {})
        if a['unknown_sources']:
            st.warning('존재하지 않는 Source ID'); table(a['unknown_sources'])
        st.caption('Coverage는 유효한 Source ID 연결만 측정하며 실제 근거의 의미적 적합성을 검증하지 않습니다. 다중 출처 관계는 각 SourceUnit에 한 번씩 집계합니다.')
    
    with graph:
        st.subheader('Graph Topology')
        scalar_table(reports,'graph')
        bars(reports,'graph',['nodes','edges','components','largest_component'],'Graph size & components')
        bars(reports,'graph',['largest_component_ratio','leaf_node_ratio','top5_degree_share','density'],'Graph ratios (%)',percent=True)
        rows=[{'experiment':r['label'],'rank':i+1,'nodes':n} for r in reports for i,n in enumerate(r['component_sizes'])]
        if rows: st.plotly_chart(px.bar(pd.DataFrame(rows),x='rank',y='nodes',color='experiment',barmode='group',title='Connected component sizes'),use_container_width=True)
        r=select_record('Degree 상세 확인',records,'degree_record'); a=reports[records.index(r)]
        if a['degree']:
            df=pd.DataFrame(a['degree'][:20]); st.plotly_chart(px.bar(df,x='degree',y='entity',orientation='h',title='Top 20 entities by neighbor degree'),use_container_width=True)
            table(a['degree'])
        st.caption('정확히 동일한 문자열만 같은 Node. 고유 SPO는 MultiDiGraph Edge로 보존합니다. Density·Degree·Component·Leaf는 루프를 제거한 무방향 단순 그래프 기준입니다. In/out-degree는 고유 SPO 기준입니다.')
    
    with cross:
        st.subheader('Cross-source Connectivity')
        bars(reports,'cross_source',['cross_source_entities','source_pair_count','source_graph_components'],'Cross-source counts')
        scalar_table(reports,'cross_source')
        r=select_record('Source 연결 분석 대상',records,'cross_record')
        a=reports[records.index(r)]; names=source_name_map(r)
        exclude=st.multiselect('연결 분석에서 제외할 Entity (Hub 민감도 실험)',[x['entity'] for x in a['shared_entities']],key='excluded_'+str(records.index(r)))
        summary,shared,g=cross_source(r,excluded=exclude)
        if summary:
            table([{'metric':k,'original':a['cross_source'].get(k),'after_exclusion':v} for k,v in summary.items()])
            if shared:
                st.plotly_chart(px.bar(pd.DataFrame(shared[:20]),x='source_count',y='entity',orientation='h',title='Shared entities · linked SourceUnits'),use_container_width=True)
                table(shared)
            nodes=list(g.nodes)
            st.caption('Heatmap: 공통 Entity 수. 자기 자신과의 연결은 0. 화면 성능을 위해 최대 100개 SourceUnit을 선택합니다.')
            if nodes:
                picked=st.multiselect('Heatmap SourceUnits',nodes,default=nodes[:min(60,len(nodes))],format_func=lambda s:names.get(s,s),max_selections=min(100,len(nodes)),key='heat_'+str(records.index(r)))
                if picked:
                    z=[[g[x][y]['weight'] if g.has_edge(x,y) else 0 for y in picked] for x in picked]
                    axes=[f'{names.get(x,x)} [{x}]' for x in picked]
                    fig=go.Figure(go.Heatmap(z=z,x=axes,y=axes,colorscale='Blues',hovertemplate='%{y}<br>%{x}<br>shared entities: %{z}<extra></extra>'))
                    fig.update_layout(height=min(900,max(420,16*len(picked)+200)),title='Source connectivity matrix'); fig.update_yaxes(autorange='reversed'); st.plotly_chart(fig,use_container_width=True)
                sid=st.selectbox('탐색 시작 SourceUnit',nodes,format_func=lambda s:names.get(s,s),key='hop_start')
                hops=st.slider('최대 hop (Source-to-source)',1,5,2)
                reach=reachable(g,sid,hops); st.metric('도달 가능한 SourceUnit 수 (시작 제외)',len(reach)); table([{'label':names.get(x['source_id'],x['source_id']),**x} for x in reach])
        else: st.info('Graph 또는 SourceUnit 데이터가 없어 분석할 수 없습니다.')
        st.caption('Source 그래프는 공통 Entity를 공유할 때 연결합니다. 참조 관계 또는 검색 관련성을 검증한 그래프가 아닙니다. 제외한 Entity는 원본 데이터에 영향을 주지 않습니다.')
    
    with inspector:
        st.subheader('Triple Inspector')
        r=select_record('검토할 실험',records,'inspect_record'); names=source_name_map(r)
        query=st.text_input('S/P/O, Triple ID, Source ID 검색 (부분 일치)')
        source=st.selectbox('SourceUnit 필터',[None,*names],format_func=lambda s:'전체' if s is None else names[s])
        field=st.radio('길이 필터 및 정렬 기준',FIELDS,horizontal=True,key='inspect_field')
        min_length=st.number_input('최소 문자 수',min_value=0,max_value=10000,value=0,step=5,key='inspect_len')
        rows=inspect_triples(r,query,source,field,min_length)
        st.write(f'{len(rows)} / {len(r.triples)} triples'); table(rows)
        if rows:
            idx=st.selectbox('상세 Triple 선택',range(len(rows)),format_func=lambda i:f"{rows[i]['triple_id']} · {rows[i]['subject']} | {rows[i]['predicate']} | {rows[i]['object']}"[:180],key='inspect_item')
            t=r.triples[rows[idx]['row_index']]; st.json(t)
            by_id={u['source_id']:u for u in r.sources}
            for sid in t.get('source_ids',[]):
                u=by_id.get(sid)
                with st.expander(f'{names.get(sid,sid)} · {sid}',expanded=True):
                    if u is None: st.warning('SourceUnit을 찾을 수 없습니다.'); continue
                    st.code(u.get('text') or 'N/A',language='text'); st.json({'metadata':u.get('metadata'),'location':u.get('location')})
        invalid=r.document.get('invalid_triples')
        if isinstance(invalid,list):
            with st.expander(f'Invalid triples ({len(invalid)})'): st.json(invalid)

    with comparison:
        st.subheader('Experiment Comparison')
        baseline=st.selectbox('기준 실험',range(len(reports)),format_func=lambda i:labels[i],key='baseline')
        base=reports[baseline]['overview']; keys=['document_hash','prompt_hash','schema_hash','source_mapping_hash','source_units_hash','model','provider','temperature','context_window','max_output_tokens','thinking','reasoning_effort','llm_calls']
        conditions=[]
        for i,r in enumerate(reports):
            if i==baseline: continue
            for k in keys:
                x,y=base.get(k),r['overview'].get(k)
                conditions.append({'experiment':r['label'],'setting':k,'baseline':str(x) if x is not None else 'N/A','value':str(y) if y is not None else 'N/A','match':'N/A' if x is None or y is None else 'same' if x==y else 'different'})
        table(conditions)
        delta=compare(reports,baseline)
        if delta:
            groups=sorted({d['metric'].split('.')[0] for d in delta}); group=st.selectbox('변화량 지표 그룹',groups)
            table([d for d in delta if d['metric'].startswith(group+'.')])
        else: st.info('비교를 위해 두 개 이상의 실험을 선택하세요.')
        st.caption('delta=실험−기준. relative_change_pct는 기준 대비 변화율이며, 기준이 0이면 N/A. 비율 지표의 delta는 0~1 단위(0.05 = 5%p)입니다.')
        # Export original unrounded computed values. UI filters do not modify base report.
        st.download_button('analysis.json 저장',json.dumps({'reports':reports,'baseline':labels[baseline],'comparison':delta},ensure_ascii=False,indent=2,allow_nan=False),file_name='analysis.json',mime='application/json')
        flat=pd.DataFrame([{'experiment':r['label'],**flatten(r)} for r in reports]); st.download_button('metrics.csv 저장',flat.to_csv(index=False).encode('utf-8-sig'),file_name='metrics.csv',mime='text/csv')
        st.download_button('comparison.csv 저장',pd.DataFrame(delta).to_csv(index=False).encode('utf-8-sig'),file_name='comparison.csv',mime='text/csv')

if __name__=='__main__': main()
