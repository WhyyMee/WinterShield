"use client";
import { useState, useRef, type FormEvent } from "react";
import {
  ArrowLeft,
  ArrowUpRight,
  CheckCircle2,
  MapPin,
  Layers,
  Shirt,
} from "lucide-react";
import {
  useEffects,
  MotionSwitch,
  ScrollTools,
} from "../../components/effects";
import { Sky } from "../../components/sky";
import { Copy, Check } from "lucide-react";
import { intake } from "../../lib/intake";
import { Button } from "../../components/ui/button";
import { ErrorBox } from "../../components/common";
import scenario from "../../../data/delhi_scenario.json";
import type { Submission } from "../../lib/intake.generated";
import "./request.css";

const { shelters } = scenario;

export default function RequestPage() {
  const { still, toggle } = useEffects();
  const [units, setUnits] = useState([0, 0]);
  const [copied, setCopied] = useState("");
  const [receipt, setReceipt] = useState<Submission | null>(null);
  const [error, setError] = useState<unknown>();
  const [busy, setBusy] = useState(false);
  const last = useRef<{ signature: string; key: string } | null>(null);
  const lock = useRef(false);
  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (lock.current) return;
    const fields = new FormData(event.currentTarget);
    const values = {
      organization: String(fields.get("organization")).trim(),
      contact: String(fields.get("contact")).trim(),
      shelter_id: String(fields.get("shelter")),
      blanket: Number(fields.get("blanket")),
      jacket: Number(fields.get("jacket")),
    };
    if (values.organization.length < 2)
      return setError(new Error("Enter the NGO’s name."));
    if (!values.blanket && !values.jacket)
      return setError(new Error("Enter at least one blanket or jacket."));
    const signature = JSON.stringify(values);
    if (last.current?.signature !== signature)
      last.current = { signature, key: crypto.randomUUID() };
    const payload = {
      ...values,
      request_id: last.current.key,
      expected_version: 0,
    };
    lock.current = true;
    setBusy(true);
    setError(null);
    try {
      const result = await intake("/v1/ngo-requests", payload);
      setReceipt({ ...payload, request_id: result.reference });
      last.current = null;
      requestAnimationFrame(() =>
        document.getElementById("request-status")?.focus(),
      );
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
      lock.current = false;
    }
  }

  return (
    <main id="request-top" tabIndex={-1} className="intake-page">
      <ScrollTools target="request-top" still={still} />
      <header>
        <a href="/">
          <ArrowLeft size={18} /> Back to sign in
        </a>
        <span>WinterShield / Delhi</span>
        <MotionSwitch still={still} toggle={toggle} />
      </header>
      <section className="intake-layout">
        <div className="intake-cover">
          <Sky paused={still} />
          <p>DELHI WINTER RESPONSE</p>
          <h1>
            Request <br />
            supplies.
          </h1>
          <p>
            For NGOs supporting Delhi shelters. Tell us where supplies are
            needed and how many extra units to add.
          </p>
        </div>
        <div className="intake-paper">
          {receipt ? (
            <section
              role="status"
              className="intake-receipt"
              id="request-status"
              tabIndex={-1}
            >
              <CheckCircle2 size={42} />
              <h2>Request received</h2>
              <p>
                Pending coordinator review. Delivery has not been confirmed.
              </p>
              <strong>
                {
                  shelters.find((h) => h.shelter_id === receipt.shelter_id)
                    ?.name
                }
              </strong>
              <p>
                Blankets · {receipt.blanket} &nbsp; Jackets · {receipt.jacket}
              </p>
              <p>Keep your reference</p>
              <code>{receipt.request_id}</code>
              <button
                type="button"
                className="copy-reference"
                onClick={async () => {
                  try {
                    await navigator.clipboard.writeText(receipt.request_id);
                    setCopied("Reference copied");
                  } catch {
                    setCopied(
                      "Select the reference above to copy it manually.",
                    );
                  }
                }}
              >
                {copied === "Reference copied" ? (
                  <Check size={17} />
                ) : (
                  <Copy size={17} />
                )}
                <span aria-live="polite">{copied || "Copy reference"}</span>
              </button>
              <Button
                onClick={() => {
                  setReceipt(null);
                  setUnits([0, 0]);
                  setCopied("");
                  requestAnimationFrame(() =>
                    document
                      .querySelector<HTMLInputElement>(
                        'input[name="organization"]',
                      )
                      ?.focus(),
                  );
                }}
              >
                Request for another shelter
              </Button>
              <a href="/">Back to sign in</a>
            </section>
          ) : (
            <form
              onInput={(e) => {
                const form = new FormData(e.currentTarget);
                setUnits(["blanket", "jacket"].map((k) => Number(form.get(k))));
              }}
              method="post"
              action="/request"
              onSubmit={send}
            >
              <h2>NGO request</h2>
              <p>All submissions go to the coordinator for review.</p>
              <fieldset disabled={busy}>
                <label>
                  NGO name
                  <input
                    name="organization"
                    autoComplete="organization"
                    required
                    minLength={2}
                    maxLength={100}
                  />
                </label>
                <label>
                  NGO contact email
                  <input
                    type="email"
                    name="contact"
                    required
                    maxLength={160}
                    autoComplete="email"
                    pattern=".+@.+[.].+"
                  />
                </label>
                <label>
                  <span>
                    <MapPin size={16} /> Delivery shelter
                  </span>
                  <select name="shelter" defaultValue="" required>
                    <option value="" disabled>
                      Choose a shelter
                    </option>
                    {shelters.map((h) => (
                      <option key={h.shelter_id} value={h.shelter_id}>
                        {h.shelter_id} · {h.name}
                      </option>
                    ))}
                  </select>
                </label>
                <div className="intake-amount">
                  <label>
                    <span>
                      <Layers size={17} /> Blankets
                    </span>
                    <input
                      type="number"
                      min="0"
                      max="10000"
                      step="1"
                      name="blanket"
                      inputMode="numeric"
                      placeholder="0"
                    />
                  </label>
                  <label>
                    <span>
                      <Shirt size={17} /> Jackets
                    </span>
                    <input
                      type="number"
                      min="0"
                      max="10000"
                      step="1"
                      name="jacket"
                      inputMode="numeric"
                      placeholder="0"
                    />
                  </label>
                </div>
                <p>
                  Enter additional whole units. Leave an item blank if it isn’t
                  needed.
                </p>
                <output className="request-total" aria-live="polite">
                  {units.every(
                    (x) => Number.isInteger(x) && x >= 0 && x <= 10000,
                  ) ? (
                    <>
                      <span>Total requested</span>
                      <b>
                        {units[0] + units[1]}{" "}
                        {units[0] + units[1] === 1 ? "item" : "items"}
                      </b>
                    </>
                  ) : (
                    "Enter 0 to 10,000 whole units per item."
                  )}
                </output>
                <ErrorBox error={error} />
                <Button type="submit">
                  {busy ? "Submitting…" : "Submit request"}
                  <ArrowUpRight size={19} />
                </Button>
              </fieldset>
              <p>
                Use an organization inbox. Do not enter beneficiary details.
                Your email is visible to coordinators while this request is
                pending.
              </p>
            </form>
          )}
        </div>
      </section>
      <footer>
        Planning aid only. Not validated for medical or emergency use. All
        shelters, volunteers and demand are simulated.
      </footer>
    </main>
  );
}
