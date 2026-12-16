"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  CheckCircle2,
  Pause,
  Play,
  ShieldCheck,
  Star,
} from "lucide-react";

type TestimonyReel = {
  id: string;
  sceneTitle: string;
  imageSrc: string;
  imageAlt: string;
  motionClass: string;
  speaker: string;
  role: string;
  brand: string;
  city: string;
  flowTag: string;
  quote: string;
  captions: string[];
  highlightLabel: string;
  highlightValue: string;
  initials: string;
  accent: string;
};

const demoReels: TestimonyReel[] = [
  {
    id: "northstar",
    sceneTitle: "01 · Founder Confidence",
    imageSrc: "/images/ai-reel-founder.jpg",
    imageAlt:
      "Founder calmly smiling while viewing Reconciled & Settled dashboard on laptop in a sunlit Bengaluru office",
    motionClass: "ken-burns-a",
    speaker: "Meera Iyer",
    role: "Founder (Seeded Demo Workspace)",
    brand: "Northstar Living",
    city: "Bengaluru",
    flowTag: "4-Way Safe Hands",
    quote:
      "Seeing expected rate-card net, gateway report, and actual HDFC bank UTR in one drawer stopped our team from chasing T+2 timing delays as losses.",
    captions: [
      "\"Every rupee from checkout to bank UTR stays accounted for—so our founders stay in safe hands without Monday spreadsheet panic.\"",
      "\"RupeeSutra separates normal T+2 settlement timing from genuine Cashfree deductions and courier weight disputes.\"",
      "\"Every flagged rupee links directly to the order, AWB, UTR, and an editable evidence pack—never guessed.\"",
    ],
    highlightLabel: "Safe-Hands Trace",
    highlightValue: "₹4,83,500 Reconciled",
    initials: "MI",
    accent: "#16654e",
  },
  {
    id: "kayaveda",
    sceneTitle: "02 · 4-Way Safe Check",
    imageSrc: "/images/ai-reel-finance.jpg",
    imageAlt:
      "Finance manager reviewing Orders, Gateway, Courier, and Bank UTR verification pipeline with green Verified badges",
    motionClass: "ken-burns-b",
    speaker: "Rohan Mehta",
    role: "Head of Finance (Sample Persona)",
    brand: "KayaVeda Naturals",
    city: "Mumbai",
    flowTag: "UTR & Shield Gate",
    quote:
      "Unmatched bank credits stay out of received totals until a reviewer confirms the UTR—our books finally tie out cleanly without manual guesswork.",
    captions: [
      "\"Orders, Gateway, Courier, and Bank UTR lock together under one deterministic ledger you can trust at month-end close.\"",
      "\"Low-confidence bank matches wait safely in Match Review until a finance reviewer explicitly approves them.\"",
      "\"Zero silent auto-claims and zero invented figures—your audit trail stays clean end to end.\"",
    ],
    highlightLabel: "Control Highlight",
    highlightValue: "100% Human-Gated",
    initials: "RM",
    accent: "#1d4ed8",
  },
  {
    id: "urbanthread",
    sceneTitle: "03 · COD Batch Review",
    imageSrc: "/images/ai-reel-ops.jpg",
    imageAlt:
      "Operations lead calmly reviewing COD Remittance Batches marked Ready for Review on desktop monitor",
    motionClass: "ken-burns-c",
    speaker: "Kabir Deshmukh",
    role: "Operations Lead (Sample Persona)",
    brand: "UrbanThread Apparel",
    city: "Pune",
    flowTag: "COD & Refund Control",
    quote:
      "COD remittance variances and stuck refunds surface automatically with Ready-for-Review packs, keeping ops and finance aligned in minutes.",
    captions: [
      "\"Every COD remittance batch comes cleanly marked Ready for Review before anyone emails a courier partner.\"",
      "\"Duplicate refunds, missing warehouse scans, and unexpected RTO fees surface by provider and city.\"",
      "\"Ops and finance finally work from the same verified source of truth—no blind spots left.\"",
    ],
    highlightLabel: "Ops Readiness",
    highlightValue: "Ready for Review",
    initials: "KD",
    accent: "#6d28d9",
  },
];

const CAPTION_STEP_MS = 90;
const SCENE_DURATION_SEC = 12;

function formatClock(totalSec: number): string {
  const safe = Math.max(0, Math.floor(totalSec));
  const m = Math.floor(safe / 60);
  const s = safe % 60;
  return `${m}:${s < 10 ? "0" : ""}${s}`;
}

export function VideoShowcase({ videoSrc }: { videoSrc?: string }) {
  const sectionRef = useRef<HTMLElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const [activeIdx, setActiveIdx] = useState(0);
  const [captionIdx, setCaptionIdx] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);

  const activeReel = demoReels[activeIdx];
  const totalCaptions = activeReel.captions.length;
  const sceneFraction = (captionIdx + progress / 100) / totalCaptions;
  const totalSec = demoReels.length * SCENE_DURATION_SEC;
  const elapsedSec = (activeIdx + sceneFraction) * SCENE_DURATION_SEC;

  // Auto-play / pause as user scrolls into or out of the video section (silent)
  useEffect(() => {
    const el = sectionRef.current;
    if (!el) return;
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries[0]?.isIntersecting ?? false;
        setPlaying(visible);
        if (videoRef.current) {
          if (visible) {
            void videoRef.current.play().catch(() => {});
          } else {
            videoRef.current.pause();
          }
        }
      },
      { threshold: 0.25 },
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // Advance captions & visual scenes smoothly while playing
  useEffect(() => {
    if (!playing || videoSrc) return;
    const tick = window.setInterval(() => {
      setProgress((prev) => {
        const next = prev + 2.2;
        if (next >= 100) {
          setCaptionIdx((c) => {
            const nextCap = c + 1;
            if (nextCap >= totalCaptions) {
              setActiveIdx((r) => (r + 1) % demoReels.length);
              return 0;
            }
            return nextCap;
          });
          return 0;
        }
        return next;
      });
    }, CAPTION_STEP_MS);
    return () => window.clearInterval(tick);
  }, [playing, videoSrc, totalCaptions]);

  function selectScene(idx: number) {
    setActiveIdx(idx);
    setCaptionIdx(0);
    setProgress(0);
    setPlaying(true);
  }

  return (
    <section
      ref={sectionRef}
      className="marketing-video-section"
      aria-label="Product walkthrough and customer trust reviews"
    >
      <div className="video-section-header">
        <div>
          <span className="marketing-eyebrow">
            <i aria-hidden="true" />
            PRODUCT WALKTHROUGH · SAFE HANDS REEL
          </span>
          <h2>Feel confident your money is in <em>safe hands.</em></h2>
          <p>
            Auto-plays silently as you scroll. See founders, finance heads, and ops leads verify orders, gateways, couriers, and bank UTRs in calm control (illustrative sample personas).
          </p>
        </div>
        <Link className="marketing-button" href="#trust-guarantees">
          Trust guarantees <ArrowUpRight size={15} />
        </Link>
      </div>

      <div className="marketing-video-grid">
        <div className="video-player-card">
          <div className="video-player-top">
            <span className="video-live-badge">
              <b className={playing ? "pulse" : ""} />
              {playing ? "PLAYING ON SCROLL · SILENT REEL" : "PAUSED · CLICK TO PLAY"}
            </span>
            <span className="video-duration-pill">
              Walkthrough · {formatClock(elapsedSec)} / {formatClock(totalSec)}
            </span>
          </div>

          {videoSrc ? (
            <video ref={videoRef} className="video-element" controls muted loop playsInline>
              <source src={videoSrc} type="video/mp4" />
            </video>
          ) : (
            <div className="ai-cinema-shell">
              <div
                className={`ai-cinema-viewport ${playing ? "is-playing" : "is-paused"}`}
                onClick={() => setPlaying((cur) => !cur)}
                role="button"
                tabIndex={0}
                aria-label={playing ? "Pause product walkthrough" : "Play product walkthrough"}
                onKeyDown={(e) => {
                  if (e.key === " " || e.key === "Enter") {
                    e.preventDefault();
                    setPlaying((cur) => !cur);
                  }
                }}
              >
                {demoReels.map((reel, idx) => (
                  <img
                    key={reel.id}
                    src={reel.imageSrc}
                    alt={reel.imageAlt}
                    className={`ai-cinema-frame ${reel.motionClass} ${idx === activeIdx ? "active" : ""}`}
                  />
                ))}

                <div className="ai-cinema-scrim" />

                <div className="ai-cinema-hud-top">
                  <span className="ai-hud-pill">
                    <ShieldCheck size={13} /> Verified Ledger · Human-Gated
                  </span>
                  <span className="ai-hud-chapter">
                    0{activeIdx + 1} / 0{demoReels.length}
                  </span>
                </div>

                {!playing && (
                  <div className="ai-center-play" aria-hidden="true">
                    <Play size={26} fill="currentColor" />
                  </div>
                )}

                <div className="ai-cinema-lower-third">
                  <div className="ai-speaker-bar">
                    <div className="ai-avatar-ring" style={{ background: activeReel.accent }}>
                      <span>{activeReel.initials}</span>
                    </div>
                    <div className="ai-speaker-meta">
                      <strong>{activeReel.speaker}</strong>
                      <span>{activeReel.role} · {activeReel.brand} ({activeReel.city})</span>
                    </div>
                    <span className="ai-verified-chip">
                      <CheckCircle2 size={13} /> {activeReel.highlightValue}
                    </span>
                  </div>

                  <div className="ai-subtitle-bar">
                    <p>{activeReel.captions[captionIdx]}</p>
                  </div>
                </div>
              </div>

              <div className="ai-cinema-controls">
                <div className="ai-video-controls">
                  <button
                    type="button"
                    className="video-play-toggle"
                    onClick={() => setPlaying((cur) => !cur)}
                  >
                    {playing ? <Pause size={13} /> : <Play size={13} />}
                    {playing ? "Pause" : "Play"}
                  </button>

                  <div className="ai-chapter-timeline" aria-label="Walkthrough chapters timeline">
                    {demoReels.map((reel, idx) => {
                      const segWidth = idx < activeIdx ? 100 : idx > activeIdx ? 0 : sceneFraction * 100;
                      return (
                        <button
                          key={reel.id}
                          type="button"
                          className="ai-chapter-segment"
                          aria-label={`Jump to ${reel.sceneTitle}`}
                          onClick={() => selectScene(idx)}
                        >
                          <span className="ai-chapter-fill" style={{ width: `${segWidth}%` }} />
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="ai-reel-switcher">
                  {demoReels.map((reel, idx) => (
                    <button
                      key={reel.id}
                      type="button"
                      className={idx === activeIdx ? "ai-reel-tab active" : "ai-reel-tab"}
                      onClick={() => selectScene(idx)}
                    >
                      <strong>{reel.sceneTitle}</strong>
                      <span>{reel.brand} · {reel.flowTag}</span>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          <div className="video-player-foot">
            <span>
              <ShieldCheck size={14} /> Illustrative walkthrough &amp; sample personas—replaced with customer-approved recordings post-pilot.
            </span>
            <Link href="/app?mode=signup">Try live workspace →</Link>
          </div>
        </div>

        <div className="reviews-column">
          {demoReels.map((item, idx) => (
            <article
              key={item.id}
              className={idx === activeIdx ? "review-card active" : "review-card"}
              onClick={() => selectScene(idx)}
            >
              <div className="review-card-top">
                <div className="review-stars" aria-label="Illustrative 5-star preview">
                  {[0, 1, 2, 3, 4].map((s) => (
                    <Star key={s} size={13} fill="#eab308" color="#eab308" />
                  ))}
                </div>
                <span className="story-state">DEMO PERSONA</span>
              </div>
              <p className="review-quote">“{item.quote}”</p>
              <div className="review-author">
                <span className="review-avatar" style={{ background: item.accent }}>{item.initials}</span>
                <div>
                  <strong>{item.speaker}</strong>
                  <span>{item.role} · {item.brand}</span>
                </div>
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
