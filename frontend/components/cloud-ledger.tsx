import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BookOpen } from "lucide-react";
import { command, time, type API, type Item } from "../lib/api";
import type { Work } from "./workspace";
import { Sheet } from "./ui/sheet";
import { Button } from "./ui/button";
import { ErrorBox } from "./common";

export function CloudLedger({api,item,version}:{api:API;item:Item;version:number}) {
  const [open, show] = useState(false);
  const entries = useQuery({
    enabled:open, queryKey:["ledger",item,version],
    queryFn:()=>api("/v1/ledger"),
  });
  return <div className="cloud-ledger">
    <Button variant="outline" onClick={()=>show(true)}><BookOpen/>View {item} ledger · {version}</Button>
    {open && <Sheet title="Activity ledger" close={()=>show(false)}>
      {entries.isPending && <div role="status">Retrieving entries…</div>}
      <ErrorBox error={entries.error}/>
      {[...(entries.data ?? [])].reverse().map(e=><article key={e.request_id}>
        <strong>#{e.sequence} · {e.action} · {e.quantity} units</strong>
        <p>{e.reason}</p><p>{time(e.timestamp)} · {e.actor}</p>
        <p>{e.target} · v{e.prior_version} → v{e.new_version}</p>
        <small>{e.request_id}</small>
      </article>)}
    </Sheet>}
  </div>;
}

export function CloudForecast({w}:{w:Work}) {
  const [busy,setBusy] = useState(false);
  const [message,setMessage] = useState("");
  async function change(source:"open"|"replay") {
    setBusy(true);
    setMessage("Updating the shared forecast…");
    try {
      const response = await fetch("/v1/forecast",{
        method:"POST",headers:{"Content-Type":"application/json","X-WS-Item":w.s.item},
        body:JSON.stringify({...command(w.b.zones[0].version,"Coordinator forecast selection · "+source),source})
      });
      if (response.status === 401) {window.location.replace("/");return;}
      if (!response.ok) throw Error("Refresh the board and check the current forecast before retrying.");
      w.setReport(null);
      await w.refresh();
      setMessage("Forecast selection recorded. Check the active source and any holds above.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not update the forecast.");
    } finally {setBusy(false);}
  }
  return <>
    <p>Changing this item’s shared forecast clears manual priorities and invalidates previous drafts. Stock and tasks stay in place.</p>
    <div className="row">
      <Button disabled={busy} onClick={()=>change("open")}>Refresh Open-Meteo</Button>
      <Button disabled={busy} variant="outline" onClick={()=>change("replay")}>Use simulated replay</Button>
    </div>
    <p role="status">{message}</p>
  </>;
}
