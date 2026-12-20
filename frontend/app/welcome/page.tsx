"use client";
import { useState } from "react";
import {
  ArrowDown,
  ArrowUpRight,
  Check,
  ChevronRight,
  HeartHandshake,
  ClipboardList,
  Route,
  MapPin,
} from "lucide-react";
import { Sky, Wordmark } from "../../components/sky";
import {
  useEffects,
  ScrollTools,
  MotionSwitch,
  jumpTo,
} from "../../components/effects";
import { disclaimer } from "../../lib/api";
import "./welcome.css";

const steps = [
  {
    name: "Request supplies",
    role: "NGO",
    icon: ClipboardList,
    copy: "Choose a shelter and enter the extra blankets and jackets it needs. Keep the reference number after you submit.",
  },
  {
    name: "Review and plan",
    role: "Coordinator",
    icon: Route,
    copy: "The nearest on-duty team reviews the request. A coordinator checks available stock and volunteer capacity before approving a plan.",
  },
  {
    name: "Deliver and confirm",
    role: "Volunteer",
    icon: HeartHandshake,
    copy: "Claim a load, confirm pickup, then record the units the shelter accepts. Unaccepted items stay in transit until redirected or returned.",
  },
];
export default function Welcome() {
  const { still, toggle } = useEffects();
  const [step, select] = useState(0);
  const Icon = steps[step].icon;
  return (
    <main className="gate">
      <ScrollTools target="entry" still={still} />
      <section
        className="horizon"
        id="entry"
        tabIndex={-1}
        aria-label="WinterShield sign in"
      >
        <Sky paused={still} />
        <div className="horizon-head">
          <Wordmark />
          <div className="gate-controls">
            <button onClick={() => jumpTo("guide", still)}>
              How it works <ArrowDown size={16} />
            </button>
            <MotionSwitch still={still} toggle={toggle} />
          </div>
        </div>
        <div className="horizon-type">
          <p className="horizon-kicker">Delhi winter response</p>
          <h1>WinterShield</h1>
          <p className="gate-intro">
            Coordinate blanket and jacket deliveries to Delhi’s shelters.
          </p>
          <div
            className="gate-error"
            role="alert"
            suppressHydrationWarning
          ></div>
          <div className="gate-actions">
            <a className="gate-login" href="/auth/login">
              Sign in with Cognito <ArrowUpRight size={19} />
            </a>
            <a className="request" href="/request">
              Request
            </a>
          </div>
          <p className="gate-hint">
            NGOs can request supplies without signing in.
          </p>
        </div>
        <div className="horizon-bottom">
          <div className="horizon-meta">
            <span>
              <MapPin />
              Delhi, India <i /> Simulation
            </span>
            <button onClick={() => jumpTo("guide", still)}>
              Explore <ArrowDown />
            </button>
          </div>
        </div>
      </section>
      <section
        id="guide"
        className="gate-guide shell"
        tabIndex={-1}
        aria-labelledby="guide-label"
      >
        <div className="arrival">
          <p className="dispatch-caption">How it works</p>
          <h2 id="guide-label">
            From request
            <br />
            to delivery.
          </h2>
          <div className="gate-steps">
            {steps.map(({ name, copy }, i) => (
              <div className="gate-step" key={name}>
                <button
                  type="button"
                  onClick={() => select(i)}
                  aria-expanded={i === step}
                  aria-disabled={i === step}
                  aria-controls={"stage-" + i}
                >
                  <small>0{i + 1}</small>
                  {name}
                  <ChevronRight size={20} />
                </button>
                <p id={"stage-" + i} hidden={i !== step}>
                  {copy}
                </p>
              </div>
            ))}
          </div>
        </div>
        <div className="guide-visual arrival">
          <div
            key={step}
            className={"guide-photo location-O" + (step + 1)}
            aria-hidden
          />
          <div className="guide-label">
            <Icon size={24} />
            {steps[step].role}
          </div>
          <div className="guide-scale" aria-hidden>
            {steps.map(({ name }, i) => (
              <span key={name} className={i <= step ? "reached" : ""}>
                {i < step ? <Check size={14} /> : i + 1}
              </span>
            ))}
          </div>
        </div>
      </section>
      <footer className="shell horizon-foot">
        <button
          className="gate-home"
          onClick={() => jumpTo("entry", still)}
          title="Back to sign in"
        >
          <Wordmark />
        </button>
        <p>{disclaimer}</p>
        <a href="/request">
          Request supplies <ArrowUpRight size={17} />
        </a>
      </footer>
    </main>
  );
}
