import {
  AlertCircle,
  AlertTriangle,
  BookOpen,
  Send,
  Sparkles,
} from "lucide-react";
import { useState, type FormEvent } from "react";

import { knowledgeApi } from "@/api/knowledgeApi";
import { SvgProgressBar } from "@/components/dashboard/SvgProgressBar";
import { sourceTypeBadgeVariant } from "@/components/knowledge/knowledgeBadges";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import type { ApiError } from "@/types/api";
import type { RAGAnswerResponse } from "@/types/knowledge";
import { formatLabel } from "@/utils/formatters";

interface RagAssistantPanelProps {
  llmConfigured: boolean | null;
}

export function RagAssistantPanel({ llmConfigured }: RagAssistantPanelProps) {
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState(5);
  const [threshold, setThreshold] = useState(0.3);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [result, setResult] = useState<RAGAnswerResponse | null>(null);

  async function handleAsk(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = query.trim();
    if (!cleaned) {
      setErrorMessage("Enter a support question before submitting.");
      return;
    }

    setLoading(true);
    setErrorMessage(null);
    setResult(null);
    try {
      const response = await knowledgeApi.askRag({
        query: cleaned,
        top_k: topK,
        similarity_threshold: threshold,
      });
      setResult(response);
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(
        normalized.message || "Unable to generate a grounded answer.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      {llmConfigured === false && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-warning-soft px-4 py-3 text-xs text-amber-900"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          <div>
            <p className="font-semibold">LLM provider not configured</p>
            <p className="mt-0.5 text-amber-800">
              Set <code className="font-mono">LLM_API_KEY</code> on the backend to
              enable answer generation. Queries with zero matching chunks still
              return an insufficient-context notice, and Semantic Search works
              without an LLM key.
            </p>
          </div>
        </div>
      )}

      <Card>
        <CardHeader
          title="Ask Knowledge Base (Grounded RAG)"
          description="Single-turn Q&A grounded exclusively in retrieved pgvector chunks. No multi-turn history is stored by the backend."
        />
        <CardContent className="pt-0">
          <form onSubmit={handleAsk} className="space-y-4">
            <div className="flex flex-col gap-1.5">
              <label
                htmlFor="rag-query-input"
                className="text-xs font-medium text-ink"
              >
                Question
              </label>
              <textarea
                id="rag-query-input"
                rows={3}
                placeholder="e.g., How have duplicate subscription invoices been resolved previously?"
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                  if (errorMessage) setErrorMessage(null);
                }}
                maxLength={4000}
                className="w-full resize-y rounded-lg border border-line bg-surface px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-subtle transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              />
            </div>

            <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
              <div className="flex flex-wrap items-center gap-4">
                <label className="flex flex-col gap-1 text-xs font-medium text-ink-secondary">
                  <span>Top-K sources</span>
                  <input
                    type="number"
                    min={1}
                    max={20}
                    value={topK}
                    onChange={(event) =>
                      setTopK(
                        Math.max(1, Math.min(20, Number(event.target.value) || 1)),
                      )
                    }
                    className="h-9 w-24 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </label>
                <label className="flex flex-col gap-1 text-xs font-medium text-ink-secondary">
                  <span>Min similarity (0–1)</span>
                  <input
                    type="number"
                    min={0}
                    max={1}
                    step={0.05}
                    value={threshold}
                    onChange={(event) =>
                      setThreshold(
                        Math.max(0, Math.min(1, Number(event.target.value) || 0)),
                      )
                    }
                    className="h-9 w-28 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </label>
              </div>

              <Button
                type="submit"
                size="sm"
                isLoading={loading}
                leftIcon={<Send className="h-3.5 w-3.5" />}
              >
                Ask Assistant
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {errorMessage && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-danger-soft px-4 py-3 text-xs text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{errorMessage}</span>
        </div>
      )}

      {result && (
        <div className="space-y-4">
          <Card>
            <CardHeader
              title={
                result.insufficient_context
                  ? "Insufficient Supporting Knowledge"
                  : "Grounded Answer"
              }
              description={
                result.insufficient_context
                  ? "No knowledge chunks met the similarity threshold. The LLM was not called."
                  : `Generated from ${result.retrieval_count} retrieved source${result.retrieval_count === 1 ? "" : "s"}${result.model_name ? ` · ${result.model_name}` : ""}`
              }
              action={
                result.insufficient_context ? (
                  <Badge variant="warning" dot>
                    No Matches
                  </Badge>
                ) : (
                  <Badge variant="success" dot>
                    Grounded
                  </Badge>
                )
              }
            />
            <CardContent className="pt-0">
              <div
                className={
                  result.insufficient_context
                    ? "rounded-lg border border-amber-200 bg-warning-soft/60 p-4 text-sm leading-relaxed text-amber-950"
                    : "rounded-lg border border-line bg-canvas/60 p-4 text-sm leading-relaxed whitespace-pre-wrap text-ink"
                }
              >
                <div className="flex items-start gap-2.5">
                  {result.insufficient_context ? (
                    <AlertTriangle
                      className="mt-0.5 h-4 w-4 shrink-0 text-amber-700"
                      aria-hidden="true"
                    />
                  ) : (
                    <Sparkles
                      className="mt-0.5 h-4 w-4 shrink-0 text-accent"
                      aria-hidden="true"
                    />
                  )}
                  <p>{result.answer}</p>
                </div>
              </div>
            </CardContent>
          </Card>

          {result.sources.length > 0 && (
            <Card>
              <CardHeader
                title={`Source Citations (${result.sources.length})`}
                description="Actual pgvector excerpts supplied as untrusted reference context."
              />
              <CardContent className="space-y-3 pt-0">
                {result.sources.map((source, index) => {
                  const pct = Math.max(0, Math.min(100, source.similarity_score * 100));
                  return (
                    <div
                      key={`${source.source_type}-${source.source_id ?? "na"}-${index}`}
                      className="rounded-lg border border-line bg-surface p-3.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="inline-flex items-center gap-1 rounded-md bg-accent-soft px-2 py-0.5 font-mono text-[11px] font-semibold text-accent-strong">
                            <BookOpen className="h-3 w-3" aria-hidden="true" />
                            Source {index + 1}
                          </span>
                          <Badge variant={sourceTypeBadgeVariant(source.source_type)}>
                            {formatLabel(source.source_type)}
                          </Badge>
                          {source.source_id !== null && (
                            <span className="font-mono text-[11px] text-ink-muted">
                              ID #{source.source_id}
                            </span>
                          )}
                        </div>
                        <span className="font-mono text-[11px] font-semibold text-ink tabular-nums">
                          {source.similarity_score.toFixed(4)} cosine
                        </span>
                      </div>
                      <div className="mt-2">
                        <SvgProgressBar
                          percentage={pct}
                          color="#4f46e5"
                          label={`Source ${index + 1} similarity`}
                        />
                      </div>
                      <p className="mt-2.5 text-xs leading-relaxed text-ink-secondary">
                        {source.excerpt}
                      </p>
                    </div>
                  );
                })}
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
