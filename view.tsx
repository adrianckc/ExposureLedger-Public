import {useState} from "react"
import {Context,Data,Translate} from "./client"

export function theme(tr:Translate){return {
 mark:"M3 6H29V25H3ZM3 7L16 17L29 7M3 25L12 15M29 25L20 15",
 eyebrow:tr("BEC INVESTIGATION","商業電郵詐騙調查"),title:tr("Mailbox exposure","郵箱外傳風險"),review:tr("Message ledger","郵件核對"),
 samples:["01 財務郵箱","02 追蹤紀錄矛盾","03 內部動作","04 歷程不完整"]}}

export function Review({data:c,report:r,tr,time}:Context){
 const [filter,setFilter]=useState("all"),[pos,set]=useState(()=>Math.max(0,r.ledger.slice(0,10).findIndex((m:Data)=>m.routes.length))),[rev,select]=useState("")
 const [page,go]=useState(0)
 const names:Data={confirmed:tr("Confirmed","已證實"),potential:tr("Potential","可能"),blocked:tr("Blocked","已阻擋"),unknown:tr("Unknown","未明"),outside:tr("Outside","範圍外"),local:tr("Local","內部處理")}
 const actions:Data={forward:tr("Forward","轉寄"),redirect:tr("Redirect","重新導向"),move:tr("Move","移動"),delete:tr("Delete","刪除")}
 const reason:Data={condition_missing:tr("Condition data missing","欠缺條件資料"),mailbox_action:tr("Internal action only","只屬內部動作"),conflicting_trace:tr("Contradictory results","追蹤紀錄互相矛盾"),delivery_trace:tr("Delivery trace linked","配對到送遞紀錄"),block_trace:tr("Explicit block trace","明確阻擋紀錄"),trace_gap:tr("Trace interval incomplete","追蹤時段不完整"),deferred:tr("Deferred, no final result","延後處理，未有最終結果"),rule_only:tr("Rule matched without delivery evidence","符合條件但欠缺送遞證據")}
 const left=Date.parse(c.start),span=Date.parse(c.end)-left
 const x=(s:string)=>100*(Date.parse(s)-left)/span
 const rows=r.ledger.filter((v:Data)=>(filter==="all"||v.outcome===filter)&&(!rev||v.routes.some((k:Data)=>k.revision===rev)))
 const item=rows[pos],msg=c.messages.find((k:Data)=>k.id===item?.id)
 const focus=(code:string,revision="")=>{setFilter(code);select(revision);go(0);set(0)}
 const move=(p:number)=>{go(p);set(p*10)}
 return <>
 <div className="between"><div><code>{c.mailbox} · {c.case_id}</code><h2>{r.received} {tr("received","封郵件")} · {r.active} {tr("during active rules","封於規則生效時收到")} · {r.matched} {tr("external matches","封符合外部條件")}</h2></div>
 <span className={r.unmatched.length||!r.history_complete?"warn":"muted"}>{r.unmatched.length} {tr("unlinked traces","筆未配對紀錄")} · {r.duplicates} {tr("duplicates","筆重複")}</span></div>
 {!r.history_complete&&<p className="warn">{tr("Incomplete rule history. Unconfirmed in-scope messages remain unknown.","規則歷程不完整。未能確認的範圍內郵件會保留為未明。")}</p>}
 <div className="metrics">{Object.keys(names).slice(0,4).map(k=><div key={k}><b>{r.counts[k]}</b>{names[k]}</div>)}</div>
 <section className="plot"><div className="between"><h3>{tr("Rule activity","規則生效時段")}</h3><code>{time(c.start)} → {time(c.end)}</code></div>
 <p>{tr("Select an interval to isolate candidate messages. Gaps in trace coverage stay visible.","選擇生效時段，篩選相關郵件。底行顯示追蹤紀錄的覆蓋範圍。")}</p>
 <div className="tracks">
 {r.windows.map((w:Data)=><button key={w.revision} className="band" aria-pressed={rev===w.revision} onClick={()=>focus("all",rev===w.revision?"":w.revision)}>
  <span>{w.revision} · {actions[w.action]}</span>
  <svg width="100%" height="15" aria-hidden="true"><rect width="100%" height="15" rx="3" fill="#223348"/><rect x={x(w.start)+"%"} width={Math.max(0,x(w.end)-x(w.start))+"%"} height="15" rx="3" fill={w.external?"var(--accent)":"#94a7c0"}/></svg>
  <code>{w.candidates}</code>
 </button>)}
 <div className="band"><span>{tr("Trace coverage","追蹤覆蓋")}</span>
 <svg width="100%" height="12" aria-label="Trace intervals"><rect width="100%" height="12" rx="3" fill="#54343c"/>{c.trace_coverage.map((w:Data,i:number)=><rect key={i} x={x(w.start)+"%"} width={Math.max(0,x(w.end)-x(w.start))+"%"} height="12" fill="#77b5a7"/>)}</svg></div></div>
 {rev&&<p>{rev} · {r.windows.filter((w:Data)=>w.revision===rev).map((w:Data)=>time(w.start)+" → "+time(w.end))}</p>}</section>
 <div className="bar filters">{["all",...Object.keys(names)].map(k=><button key={k} aria-pressed={!rev&&filter===k} onClick={()=>focus(k)}>{k==="all"?tr("All","全部"):names[k]} {k==="all"?r.ledger.length:r.counts[k]}</button>)}</div>
 <div className="split ledger">
 <div><div className="scroll"><table><thead><tr><th>{tr("Message","郵件")}</th><th>{tr("Received","接收時間")}</th><th>{tr("Result","結果")}</th><th>{tr("Routes","路徑")}</th></tr></thead><tbody>
 {rows.slice(page*10,(page+1)*10).map((m:Data,i:number)=><tr key={m.id}><td><button aria-pressed={m===item} onClick={()=>set(page*10+i)}>{m.id}</button></td><td>{time(m.time)}</td><td className={m.outcome}>{names[m.outcome]}</td><td>{m.routes.length}</td></tr>)}
 </tbody></table></div>
 {rows.length>10&&<div className="bar"><button disabled={!page} onClick={()=>move(page-1)}>←</button>{page+1} / {Math.ceil(rows.length/10)}<button disabled={(page+1)*10>=rows.length} onClick={()=>move(page+1)}>→</button></div>}</div>
 <section className="plot message">{!item?<p>{tr("No matching messages","沒有符合條件的郵件")}</p>:<>
  <small>{item.id} / {names[item.outcome]}</small><h2>{msg.subject??tr("Subject unavailable","欠缺主旨")}</h2><p>{msg.sender||"—"} · {time(item.time)}</p>
  {!item.routes.length&&<p>{!item.in_window?tr("Outside review interval","檢視時段以外"):item.active?tr("No matching condition","未符合條件"):tr("No active rule","規則未生效")}</p>}
  {item.routes.map((q:Data)=><div key={q.revision} className="route">
   <strong>{q.rule} / {q.revision} · {actions[q.action]} · {names[q.outcome]}</strong>
   <p>{c.changes.find((h:Data)=>h.id===q.revision)?.destination||"—"}</p>
   <div className={q.outcome}>{reason[q.reason]}</div>
   {q.traces.map((k:string)=><code key={k}>{k} · {time(c.traces.find((t:Data)=>t.id===k).time)}</code>)}</div>)}
  {!!item.unmatched.length&&<p className="warn">{tr("Unlinked","未配對")} · {item.unmatched.join(", ")}</p>}
 </>}</section></div>
 <p>{tr("A delivery record cannot tell us whether the recipient read the message. A local rule match alone does not establish execution.","送遞紀錄無法證明收件人曾閱讀郵件。符合內部規則亦不足以證明已執行。")}</p>
 </>
}
