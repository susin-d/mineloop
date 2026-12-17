"use client"
import {useState,useRef,useEffect} from "react"
import {Mic,ScanLine,FlaskConical,Layers,Truck,Undo2,RefreshCw} from "lucide-react"
import {crmApi as api,apiFetch} from "@/lib/api"
import type {Site,BlockLot,Batch,Buyer,ProductLine} from "@/lib/types"
import {parse,sequence} from "./commands"
import {camera,jpeg,recognize,speak} from "./media"
import "./operator.css"

type Load={block_id:string,buyer_id:string,due:string,lot_code:string,organization_name:string}
type Reading={id:string,cube:number,kind:string,value:string}
type Draft={label:string,run:(photo?:string)=>Promise<unknown>,photo?:boolean}
const statusTa={Pressed:"அழுத்தியது",Curing:"பதப்படுத்தல்",PendingTest:"சோதனை",Held:"நிறுத்தப்பட்டது",Released:"விடுவிக்கப்பட்டது",Dispatched:"அனுப்பியது"}
const classes=["Landscaping","Masonry_IS2185","Paver_IS15658"]
export default function Operator(){
 const [sites,setSites]=useState<Site[]>([]),[site,setSite]=useState(""),[ta,setTa]=useState(false)
 const [error,setError]=useState(false)
 useEffect(()=>{
 setTa(localStorage.getItem("operatorLang")==="ta")
 api.listSites().then(s=>{setSites(s);setSite(s.length===1?s[0].id:"")}).catch(()=>{setError(true)})
 },[])
 return <main id="main-content" className="op" lang={ta?"ta":"en"}>
 <header><strong>MineLoop</strong><button className="language" onClick={()=>{localStorage.setItem("operatorLang",ta?"en":"ta");setTa(!ta)}}>{ta?"English":"தமிழ்"}</button></header>
 {error?<a href="/login?next=/operator">{ta?"உள்நுழை":"Sign in again"}</a>:site?<Workspace key={site} site={site} name={sites.find(s=>s.id===site)!.name} ta={ta} change={sites.length>1?()=>setSite(""):undefined}/>:<>{sites.map(s=><button key={s.id} onClick={()=>setSite(s.id)}>{s.name}</button>)}{!sites.length&&(ta?"தளம் கிடைக்கவில்லை":"Waiting for site access")}</>}
 </main>
}

function Workspace({site,name,ta,change}:{site:string,name:string,ta:boolean,change?:()=>void}){
 const t=(en:string,tm:string)=>ta?tm:en, lang=ta?"ta-IN":"en-IN"
 const [tab,T]=useState(0),[lots,L]=useState<BlockLot[]>([]),[id,I]=useState("")
 const [lines,P]=useState<ProductLine[]>([]),[batches,B]=useState<Batch[]>([]),[buyers,Y]=useState<Buyer[]>([]),[loads,Q]=useState<Load[]>([])
 const [batch,batchSet]=useState(""),[line,lineSet]=useState(""),[qty,qtySet]=useState("")
 const [buyer,buyerSet]=useState(""),[delay,delaySet]=useState(0)
 const [cube,C]=useState("1"),[kind,K]=useState("strength"),[value,V]=useState(""),[product,F]=useState("")
 const [readings,R]=useState<Reading[]>([]),[selected,S]=useState("")
 const [msg,M]=useState(""),[draft,D]=useState<Draft>(),[seconds,N]=useState(0),[busy,A]=useState(false)
 const [listening,H]=useState(false),[preview,U]=useState(""),[activeCam,G]=useState(false)
 const video=useRef<HTMLVideoElement>(null),abort=useRef<AbortController|null>(null)
 const timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined),mic=useRef<(()=>void)|undefined>(undefined)
 const current=useRef<Draft|undefined>(undefined),version=useRef(0)
 const root="/api/v1/sites/"+site
 const path=(lot:BlockLot)=>root+"/blocks/"+lot.id
 const post=(url:string,data:unknown)=>apiFetch(url,{method:"POST",body:JSON.stringify(data)})
 const lot=lots.find(l=>l.id===id)
 const visible=lots.filter(l=>tab===0?l.status==="PendingTest":tab===1?l.status!=="Dispatched":l.status==="Released"&&!loads.some(q=>q.block_id===l.id))
 const status=(l:BlockLot)=>ta?statusTa[l.status]:l.status==="PendingTest"?"Testing":l.status
 const failed=t("Check access and connection. Refresh before retrying.","அனுமதி, இணையத்தைச் சரிபார்த்து புதுப்பிக்கவும்.")
 function say(s:string){M(s);speak(s,lang)}
 async function refresh(){
 const v=++version.current
 try{
 const [l,p,b,y,q]=await Promise.all([api.listBlocks(site),api.listProductLines(site),api.listBatches(site),api.listBuyers(site),apiFetch<Load[]>(root+"/loads")])
 if(v!==version.current)return
 L(l);P(p.filter(x=>x.active));B(b);Y(y);Q(q)
 }catch{M(failed)}
 }
 useEffect(()=>{void refresh();return()=>{version.current++;current.current=undefined;clearTimeout(timer.current);mic.current?.();abort.current?.abort();window.speechSynthesis?.cancel()}},[site])
 useEffect(()=>{
 R([]);S("");F("");V("");U("");C("1")
 let live=true
 if(tab===0&&lot)apiFetch<Reading[]>(path(lot)+"/readings").then(r=>{if(live)R(r)}).catch(()=>{if(live)M(failed)})
 return()=>{live=false}
 },[id,tab,lots])
 function stop(){mic.current?.();H(false);window.speechSynthesis?.cancel()}
 function cancel(){
 stop();abort.current?.abort();G(false);clearTimeout(timer.current);N(0);current.current=undefined;D(undefined);A(false)
 say(t("Cancelled","ரத்து செய்யப்பட்டது"))
 }
 function ask(d:Draft){
 stop();current.current=d;D(d);M("")
 speak(d.label+t(". Save?",". சேமிக்கவா?"),lang,()=>{if(current.current===d)listen(d)})
 }
 async function save(d:Draft){
 if(current.current!==d||timer.current!==undefined&&seconds>0)return
 stop();A(true)
 let photo=preview
 if(d.photo&&!photo){
 const a=new AbortController();abort.current=a;G(true)
 try{photo=await camera(video.current!,false,a.signal);U(photo)}
 catch{if(!a.signal.aborted){cancel();say(t("Photo needed. Attach a display photo.","படம் தேவை. கருவிப் படத்தை இணைக்கவும்."))}return}
 finally{G(false)}
 }
 if(current.current!==d)return
 A(false);N(10)
 const until=Date.now()+10000
 function tick(){
 if(current.current!==d)return
 const left=Math.ceil((until-Date.now())/1000)
 if(left>0){N(left);timer.current=setTimeout(tick,Math.min(1000,until-Date.now()));return}
 current.current=undefined;N(0);A(true);timer.current=undefined
 d.run(photo).then(()=>{
 I("");U("");V("");qtySet("");D(undefined);say(t("Saved. ","சேமிக்கப்பட்டது. ")+d.label)
 return refresh()
 }).catch(()=>{D(undefined);say(failed)}).finally(()=>A(false))
 }
 tick()
 }
 function measurement(l:BlockLot,c:number,k:string,v:string){
 if(!Number.isInteger(c)||c<1||c>9999||!/^\d{1,5}(\.\d{1,3})?$/.test(v)||+v<=0)return say(t("Check cube and value","கனசதுரம் மற்றும் மதிப்பை சரிபார்க்கவும்"))
 const strength=k==="strength"
 ask({label:l.lot_code+t(", cube ",", கியூப் ")+c+", "+v+(strength?t(" megapascals"," மெகாபாஸ்கல்"):t(" kilograms"," கிலோ")),photo:strength,run:photo=>post(path(l)+"/readings",{cube:c,kind:k,value:v,photo:strength?photo:null})})
 }
 function decide(l:BlockLot,pass:boolean){
 const r=l.id===id?readings.find(x=>x.id===selected):undefined
 if(pass&&(!r||!product)){I(l.id);return say(t("Choose strength and class","வலிமை மற்றும் வகையைத் தேர்வு செய்க"))}
 ask({label:l.lot_code+(pass?t(" Pass and release "," தேர்ச்சி, விடுவி ")+product:t(" Fail and hold"," தோல்வி, நிறுத்து"))+(r?t(" cube "," கியூப் ")+r.cube+", "+r.value+" MPa":""),run:()=>post(path(l)+"/decision",{reading:r?.id,outcome:pass?"Pass":"Fail",product:pass?product:null})})
 }

