import { ArrowLeft, Construction } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";

interface SectionUnavailablePageProps {
  title: string;
  description: string;
  backendEndpoints: string[];
}

export function SectionUnavailablePage({
  title,
  description,
  backendEndpoints,
}: SectionUnavailablePageProps) {
  const navigate = useNavigate();

  return (
    <div className="animate-fade-in-up mx-auto max-w-2xl py-6">
      <Card className="overflow-hidden">
        <div className="h-1 bg-gradient-to-r from-indigo-500 via-indigo-400 to-cyan-500" />
        <CardContent className="p-8 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-accent-soft text-accent">
            <Construction className="h-6 w-6" />
          </div>
          <div className="mt-4 flex justify-center">
            <Badge variant="accent">Planned UI Module</Badge>
          </div>
          <h2 className="mt-3 text-xl font-semibold tracking-tight text-ink">
            {title}
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-ink-muted">
            {description}
          </p>

          {backendEndpoints.length > 0 && (
            <div className="mt-6 rounded-xl border border-line bg-canvas p-4 text-left">
              <p className="text-[11px] font-semibold tracking-wider text-ink-muted uppercase">
                Backend APIs Ready for This Module
              </p>
              <ul className="mt-2.5 space-y-1.5">
                {backendEndpoints.map((endpoint) => (
                  <li key={endpoint}>
                    <code className="block rounded-md bg-surface px-2.5 py-1.5 font-mono text-xs text-ink-secondary ring-1 ring-line">
                      {endpoint}
                    </code>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="mt-6 flex justify-center">
            <Button
              variant="secondary"
              leftIcon={<ArrowLeft className="h-4 w-4" />}
              onClick={() => navigate("/")}
            >
              Back to Overview
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
