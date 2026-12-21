import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Badge, KeyValues, percent } from './UI';

export default function PredictionResult({result}) {
  const explanation = result.explanation;
  return <div className="prediction-result">
    {(result.is_simulated || result.event?.is_simulated) && <div className="demo-banner">SYNTHETIC DEMONSTRATION · This model is not validated for operational detection.</div>}
    <div className="result-header"><div><span className="eyebrow">PREDICTED CATEGORY</span><h2>{result.predicted_label}</h2></div><Badge>{result.risk_assessment?.severity || (result.risk_score >= 90 ? 'Critical' : result.risk_score >= 70 ? 'High' : result.risk_score >= 40 ? 'Medium' : 'Low')}</Badge></div>
    <div className="result-metrics"><div><span>Model score</span><strong>{percent(result.confidence_score)}</strong></div><div><span>Triage risk / 100</span><strong>{result.risk_score ?? '—'}</strong></div><div><span>Inference</span><strong>{result.inference_time_ms?.toFixed(2)} ms</strong></div></div>
    <p className="subtle">Uncalibrated model score. It is not a verified probability of attack. A prediction requires analyst investigation.</p>
    {result.risk_assessment && <p>{result.risk_assessment.reason}</p>}
    <h3>Why this prediction?</h3>
    {explanation?.status === 'available' ? <><p>{explanation.text}</p><div className="chart shap-chart"><ResponsiveContainer width="100%" height={Math.max(230, explanation.features.length * 32)}><BarChart data={explanation.features} layout="vertical" margin={{left: 25, right: 30}}><CartesianGrid stroke="#263248" horizontal={false}/><XAxis type="number" stroke="#93a3bd"/><YAxis type="category" dataKey="feature" width={170} stroke="#93a3bd" tick={{fontSize: 11}}/><Tooltip contentStyle={{background: '#172237', borderColor: '#34435b'}}/><Bar dataKey="contribution" radius={[0, 3, 3, 0]}>{explanation.features.map((f, i) => <Cell key={i} fill={f.contribution >= 0 ? '#25cbd7' : '#f89469'}/>)}</Bar></BarChart></ResponsiveContainer></div><p className="subtle">{explanation.caution} Positive values support the explained class; negative values oppose it. {explanation.output_space}.</p><details><summary>Feature values and contributions</summary><KeyValues data={{features: explanation.features}}/></details></> : <p className="subtle">{explanation?.text || 'Explanation is unavailable for this prediction.'}</p>}
    <details><summary>Stored evidence and identifiers</summary><KeyValues data={result}/></details>
  </div>;
}
