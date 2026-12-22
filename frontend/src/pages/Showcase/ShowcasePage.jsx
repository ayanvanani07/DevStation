import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { ArrowRight, Bot, Cpu, FolderGit2, Layers, Shield, TerminalSquare } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import { AnimatedAccordion, useMotionPreference } from '../../motion';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import './ShowcasePage.css';

gsap.registerPlugin(ScrollTrigger);

const SHOWCASE_PILLARS = [
  {
    icon: FolderGit2,
    title: 'Project & Workspace Intelligence',
    desc: 'Read-only stack detection across Node, Python, Rust, Go, Java, Docker, and Git roots without arbitrary scripts.',
  },
  {
    icon: TerminalSquare,
    title: 'ConPTY Terminal & Local Server Mesh',
    desc: 'Real interactive shells, port diagnostics, rotating logs, and dependency-ordered server groups.',
  },
  {
    icon: Bot,
    title: 'Zero-Paid-API Universal AI',
    desc: 'Ollama, LM Studio, and llama.cpp local orchestration with Level 0–3 tool gates and DPAPI key encryption.',
  },
  {
    icon: Cpu,
    title: 'Real-Time System & Docker Telemetry',
    desc: 'WebSocket CPU/RAM/GPU metrics, DevStation-owned process lifecycle safety, and unified activity auditing.',
  },
  {
    icon: Layers,
    title: 'Workflow Automation & Quality',
    desc: 'Testable multi-step sequences combining Git, testing runners, API collections, and deployment pipelines.',
  },
  {
    icon: Shield,
    title: 'Electron Sandbox & Scoped Pairing',
    desc: 'Strict context isolation, loopback-first FastAPI agent, encrypted vaulting, and revocable browser pairing.',
  },
];

export function ShowcasePage() {
  const rootRef = useRef(null);
  const { effectiveReduced } = useMotionPreference();

  useEffect(() => {
    const el = rootRef.current;
    if (!el || effectiveReduced) return undefined;

    const ctx = gsap.context(() => {
      gsap.from('.ds-show-hero-item', {
        y: 18,
        opacity: 0,
        duration: 0.45,
        stagger: 0.08,
        ease: 'power2.out',
        clearProps: 'transform',
      });

      gsap.utils.toArray('.ds-show-card').forEach((card) => {
        gsap.from(card, {
          y: 20,
          opacity: 0,
          duration: 0.4,
          ease: 'power2.out',
          clearProps: 'transform',
          scrollTrigger: {
            trigger: card,
            start: 'top 88%',
            once: true,
          },
        });
      });
    }, el);

    return () => ctx.revert();
  }, [effectiveReduced]);

  return (
    <div ref={rootRef} className="ds-showcase">
      <section className="ds-showcase__hero">
        <div className="ds-show-hero-item">
          <Badge variant="active">DevStation · Local-First Command Center</Badge>
        </div>
        <h1 className="ds-showcase__title ds-show-hero-item">
          Unified Engineering Workspace Without Cloud Lock-In
        </h1>
        <p className="ds-showcase__lead ds-show-hero-item">
          Manage projects, interactive terminals, Git workflows, databases, Docker containers, monitoring, and local AI orchestration in one monochrome command center.
        </p>
        <div className="ds-showcase__cta ds-show-hero-item">
          <Link to="/">
            <Button variant="primary" size="md">
              <span>Open Live Dashboard</span>
              <ArrowRight size={15} />
            </Button>
          </Link>
          <Link to="/assistant/models">
            <Button variant="secondary" size="md">
              <span>Explore Local AI Engines</span>
            </Button>
          </Link>
        </div>
      </section>

      <section className="ds-showcase__grid" aria-label="Core DevStation Capabilities">
        {SHOWCASE_PILLARS.map((item) => {
          const Icon = item.icon;
          return (
            <article key={item.title} className="ds-show-card">
              <div className="ds-show-card__icon">
                <Icon size={18} strokeWidth={1.75} />
              </div>
              <h2 className="ds-show-card__title">{item.title}</h2>
              <p className="ds-show-card__desc">{item.desc}</p>
            </article>
          );
        })}
      </section>

      <section className="ds-showcase__faq" aria-label="Architecture Frequently Asked Questions">
        <h2 className="ds-showcase__section-title">Architecture &amp; Privacy Guarantees</h2>
        <div className="ds-showcase__faq-list">
          <AnimatedAccordion title="Does DevStation require a paid AI API key or cloud account?" defaultOpen>
            No. All core modules (Phases 1–15) operate standalone, and Universal AI supports free local Ollama, LM Studio, and llama.cpp servers with zero paid credits required.
          </AnimatedAccordion>
          <AnimatedAccordion title="How does DevStation isolate renderer and filesystem security?">
            Electron enforces contextIsolation, nodeIntegration: false, sandbox: true, and strict preload IPC, while Python backend endpoints enforce registered project root path-validation and DPAPI secret vaulting.
          </AnimatedAccordion>
          <AnimatedAccordion title="Can animations be turned down for performance or motion sensitivity?">
            Yes. DevStation honors OS prefers-reduced-motion automatically and provides System Default, Reduced, Minimal, and Balanced modes inside Settings.
          </AnimatedAccordion>
        </div>
      </section>
    </div>
  );
}
