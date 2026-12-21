import {useState} from 'react';
import {useApi} from '../hooks/useApi';
import {useAuth} from '../context/AuthContext';
import {api,errorMessage} from '../services/api';
import {PageTitle, Panel, KeyValues, ErrorBox} from '../components/UI';

const fields = [['user_id','User ID'],['ip_address','IP address'],['device_id','Device ID'],
  ['device_type','Device type'],['browser','Browser'],['operating_system','Operating system'],
  ['country','Country'],['city','City']];

function Assessment({item}) {
  return <details><summary>{item.input?.login_timestamp || item.event_id} · {item.subject || item.source} · {item.classification} · {item.severity} · Risk {item.risk_score}/100</summary>
    <p>Isolation Forest anomaly score {item.anomaly_score.toFixed(3)}. Scores indicate review priority.</p>
    {item.evidence.insufficient_history && <p>Limited prior history for this user.</p>}
    <KeyValues data={{source:item.source, reasons:item.reasons, triggered_rules:item.rules, evidence:item.evidence,
      recommended_steps:item.recommendation, authentication:item.input}}/></details>;
}

export default function Behaviour(){
  const {can}=useAuth();
  const [revision,refresh]=useState(0), [page,setPage]=useState(1), [profilePage,setProfilePage]=useState(1);
  const [tab,setTab]=useState('Manual'), [result,setResult]=useState(null), [error,setError]=useState(''), [busy,setBusy]=useState(false);
  const events=useApi('/uba/events?page='+page,revision), profiles=useApi('/uba/profiles?page='+profilePage,revision);
  const evaluation=useApi('/uba/evaluation'), stats=useApi('/dashboard/summary',revision);
  async function submit(e){
    e.preventDefault();
    const form=new FormData(e.currentTarget);
    setBusy(true); setError(''); setResult(null);
    try {
      let response;
      if(tab==='Manual'){
        const row=Object.fromEntries(Array.from(form).filter(([,v])=>v!==''));
        row.login_timestamp=new Date(row.login_timestamp).toISOString();
        row.failed_attempts=Number(row.failed_attempts || 0);
        response=await api.post('/uba/manual',row);
        setResult({items:[response.data]});
      } else {
        response=await api.post('/uba/predict-batch',form);
        setResult(response.data);
      }
      setPage(1); refresh(v=>v+1);
    } catch(err){setError(errorMessage(err));} finally{setBusy(false);}
  }
  return <><PageTitle title="User Behaviour Analytics" description="Review authentication activity and its behavioural evidence."/>
    <ErrorBox message={error || events.error || profiles.error || evaluation.error || stats.error}/>
    {stats.data && <Panel title="Authentication overview"><KeyValues data={{events:stats.data.authentication_events,
      successful:stats.data.successful_logins,failed:stats.data.failed_logins,normal:stats.data.normal_behaviour,
      suspicious:stats.data.suspicious_behaviour,alerts:stats.data.behaviour_alerts}}/></Panel>}
    {can('network:predict') && <Panel title="Test simulated activity"><div className="tabs">{['Manual','CSV upload'].map(t=><button key={t} className={tab===t?'active':''} onClick={()=>{setTab(t);setResult(null);}}>{t}</button>)}</div>
      <form key={tab} onSubmit={submit} className="form-stack">{tab==='Manual'?<>
        <div className="feature-grid">{fields.map(([name,label])=><label key={name}>{label}<input name={name} required={name==='user_id'}/></label>)}</div>
        <label>Login time (local)<input type="datetime-local" name="login_timestamp" required/></label>
        <label>Status<select name="login_status"><option>success</option><option>failure</option></select></label>
        <label>Failed attempts<input name="failed_attempts" type="number" min="0" max="100000" defaultValue="0"/></label>
      </>:<label>Authentication CSV<input type="file" name="file" accept=".csv" required/></label>}
      <button className="button primary" disabled={busy}>{busy?'Assessing…':'Assess activity'}</button></form>
      {result && <><h3>Assessment results</h3>{result.rejected && <KeyValues data={{normal:result.normal,suspicious:result.suspicious,alerts:result.generated_alerts,rejected:result.rejected}}/>}
      {result.items.map(item=><Assessment key={item.event_id} item={item}/>)}</>}</Panel>}
    <Panel title="Authentication event history">{events.data?.map(item=><Assessment key={item.input.event_id || item.id} item={item}/>)}
      {events.data?.length===0 && <p>No authentication events on this page.</p>}
      <button disabled={page===1} onClick={()=>setPage(page-1)}>Previous</button> <button disabled={events.data?.length!==25} onClick={()=>setPage(page+1)}>Next</button></Panel>
    <Panel title="User behaviour profiles">{profiles.data?.items.map(p=><details key={p.profile_id}><summary>{p.subject} · {p.source} · {p.event_count} events</summary><KeyValues data={{recent_observations:p.history}}/></details>)}
      <button disabled={profilePage===1} onClick={()=>setProfilePage(profilePage-1)}>Previous</button> <button disabled={profilePage*25 >= (profiles.data?.total||0)} onClick={()=>setProfilePage(profilePage+1)}>Next</button></Panel>
    {evaluation.data && <Panel title="Isolation Forest and rules · synthetic held-out evaluation"><KeyValues data={{...evaluation.data.metrics,
      matrix_order:'Actual rows and predicted columns: normal, suspicious',training: evaluation.data.train,validation:evaluation.data.validation,test:evaluation.data.test}}/></Panel>}</>;
}

