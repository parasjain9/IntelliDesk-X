import { Activity, ShieldCheck, Sparkles } from "lucide-react";
import type { ReactNode } from "react";

import { BrandMark } from "@/components/ui/BrandMark";

export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-12">
      {/* Left enterprise brand panel */}
      <div className="relative hidden flex-col justify-between overflow-hidden bg-sidebar p-10 text-slate-200 lg:col-span-5 lg:flex xl:p-12">
        {/* Restrained ambient lighting */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-28 -left-24 h-80 w-80 rounded-full bg-indigo-600/20 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute right-[-60px] bottom-[-60px] h-72 w-72 rounded-full bg-cyan-500/15 blur-3xl"
        />

        <div className="relative z-10">
          <BrandMark size="lg" inverted showWordmark />
        </div>

        <div className="relative z-10 max-w-md space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full bg-white/5 px-3 py-1 text-[11px] font-medium text-indigo-300 ring-1 ring-white/10">
            <Sparkles className="h-3.5 w-3.5" />
            Enterprise Support Intelligence
          </div>
          <h1 className="text-3xl font-semibold tracking-tight text-white leading-tight">
            Turn support volume into clear operational intelligence.
          </h1>
          <p className="text-sm leading-relaxed text-slate-400">
            IntelliDesk X unifies ticket triage, automated DBSCAN incident
            discovery, multilingual sentiment scoring, semantic retrieval, and
            grounded RAG assistance behind role-based security.
          </p>

          <ul className="space-y-3 pt-2 text-xs text-slate-300">
            <li className="flex items-start gap-3">
              <div className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-white/5 ring-1 ring-white/10">
                <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
              </div>
              <div>
                <p className="font-medium text-white">Unified AI Analysis</p>
                <p className="text-slate-400">
                  Queue routing, priority estimation, sentiment, and similar-ticket
                  lookup from a single API.
                </p>
              </div>
            </li>
            <li className="flex items-start gap-3">
              <div className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-white/5 ring-1 ring-white/10">
                <Activity className="h-3.5 w-3.5 text-cyan-400" />
              </div>
              <div>
                <p className="font-medium text-white">Incident Discovery</p>
                <p className="text-slate-400">
                  Surface recurring issues across unassigned tickets using cosine
                  DBSCAN clustering.
                </p>
              </div>
            </li>
            <li className="flex items-start gap-3">
              <div className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-white/5 ring-1 ring-white/10">
                <ShieldCheck className="h-3.5 w-3.5 text-teal-400" />
              </div>
              <div>
                <p className="font-medium text-white">Grounded &amp; Role-Aware</p>
                <p className="text-slate-400">
                  Argon2 password hashing, JWT authentication, and backend-enforced
                  RBAC.
                </p>
              </div>
            </li>
          </ul>
        </div>

        <p className="relative z-10 text-xs text-slate-500">
          IntelliDesk X · AI-Powered Customer Support Intelligence Platform
        </p>
      </div>

      {/* Right form surface */}
      <div className="flex flex-col items-center justify-center bg-canvas px-4 py-12 sm:px-6 lg:col-span-7 lg:px-12">
        <div className="mb-8 lg:hidden">
          <BrandMark size="lg" showWordmark />
        </div>
        <div className="animate-fade-in-up w-full max-w-[420px]">{children}</div>
      </div>
    </div>
  );
}
