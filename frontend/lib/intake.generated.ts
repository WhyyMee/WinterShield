// Generated from docs/intake.json using scripts/export_intake.py and npm run generate.
export type Acknowledgement = {"reference":string}
export type Decision = {"decision":"accept"|"reject";"demand_versions":Record<string,number>;"expected_version":number;"notification_id":string;"request_id":string}
export type HTTPValidationError = {"detail"?:Array<ValidationError>}
export type Impact = {"additional":number;"item":"blanket"|"jacket";"outstanding":number;"requested":number;"reviewing":number;"version":number}
export type Inbox = {"pending":Array<Notice>;"queued":number;"recent":Array<Notice>;"teams":Array<Team>;"viewer":string}
export type Notice = {"assigned_to"?:string|null;"blanket":number;"decided_at"?:string|null;"distance_m"?:number|null;"jacket":number;"notification_id":string;"organization":string;"shelter_id":string;"status":"pending"|"accepted"|"rejected";"submitted_at":string;"version":number}
export type Outcome = {"changes":Array<Impact>;"notification_id":string;"status":"accepted"|"rejected"}
export type ReserveTrial = {"expected_version":number;"hold_back":number;"item":"blanket"|"jacket";"origin_id":string;"request_id":string}
export type Review = {"changes":Array<Impact>;"contact":string;"notice":Notice}
export type Shift = {"available":boolean;"expected_version":number;"request_id":string}
export type Submission = {"blanket":number;"contact":string;"expected_version":number;"jacket":number;"organization":string;"request_id":string;"shelter_id":string}
export type Team = {"area":string;"available":boolean;"lat":number;"lon":number;"shelters":Array<string>;"until":string|null;"username":string;"version":number;"volunteers":Array<string>}
export type Trial = {"input_sha256":string;"remaining_stock":number;"shelters":Array<TrialRow>;"status":string;"version":number}
export type TrialRow = {"fcfs_proposed":number;"optimized_gap":number;"optimized_proposed":number;"priority":number|null;"priority_status":string;"shelter_id":string}
export type ValidationError = {"ctx"?:Record<string,unknown>;"input"?:unknown;"loc":Array<string|number>;"msg":string;"type":string}
export interface Operations {
"/v1/ngo-requests":{body:Submission;output:Acknowledgement}
"/v1/notifications":{body:undefined;output:Inbox}
"/v1/notifications/decision":{body:Decision;output:Outcome}
"/v1/notifications/duty":{body:Shift;output:Team}
"/v1/notifications/{notification_id}":{body:{notification_id:string};output:Review}
"/v1/plans/scenario":{body:ReserveTrial;output:Trial}
}
export const verbs={"/v1/ngo-requests":"POST","/v1/notifications":"GET","/v1/notifications/decision":"POST","/v1/notifications/duty":"POST","/v1/notifications/{notification_id}":"GET","/v1/plans/scenario":"POST"} as const

export type Transport=(path:string,method:string,body?:unknown)=>Promise<unknown>
export function client(send:Transport){
return function request<K extends keyof Operations>(path:K,...args:undefined extends Operations[K]['body']?[]:[Operations[K]['body']]):Promise<Operations[K]['output']>{
let url:string=path;const method=verbs[path],body=args[0]
if(method==='GET'&&body){
const qs=new URLSearchParams()
for(const [name,v] of Object.entries(body)){
const key='{'+name+'}'
if(url.includes(key))url=url.replace(key,encodeURIComponent(String(v)))
else qs.set(name,String(v))
}
if(qs.size)url+='?'+qs
}
return send(url,method,method==='GET'?undefined:body) as Promise<Operations[K]['output']>
}
}
