import { AlertCircle, Search } from "lucide-react";
import { useState, type FormEvent } from "react";

import { knowledgeApi } from "@/api/knowledgeApi";
import { SvgProgressBar } from "@/components/dashboard/SvgProgressBar";
import {
  KNOWLEDGE_SOURCE_OPTIONS,
  sourceTypeBadgeVariant,
} from "@/components/knowledge/knowledgeBadges";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import type { ApiError } from "@/types/api";
import type {
  KnowledgeSearchResponse,
  KnowledgeSourceType,
} from "@/types/knowledge";
import { formatLabel } from "@/utils/formatters";

export function SemanticSearchPanel() {
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState(5);
  const [threshold, setThreshold] = useState(0.3);
  const [selectedSources, setSelectedSources] = useState<KnowledgeSourceType[]>([]);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [response, setResponse] = useState<KnowledgeSearchResponse | null>(null);

  function toggleSource(source: KnowledgeSourceType) {
    setSelectedSources((prev) =>
      prev.includes(source)
        ? prev.filter((item) => item !== source)
        : [...prev, source],
    );
  }

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = query.trim();
    if (!cleaned) {
      setErrorMessage("Enter a search query.");
      return;
    }

    setLoading(true);
    setErrorMessage(null);
    setResponse(null);
    try {
      const data = await knowledgeApi.searchChunks({
        query: cleaned,
        top_k: topK,
        similarity_threshold: threshold,
        source_types: selectedSources.length > 0 ? selectedSources : undefined,
      });
      setResponse(data);
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(
        normalized.message || "Semantic vector search is currently unavailable.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader
          title="Semantic Vector Search"
          description="Query pgvector directly using paraphrase-multilingual-MiniLM-L12-v2 cosine similarity without calling the LLM."
        />
        <CardContent className="pt-0">
          <form onSubmit={handleSearch} className="space-y-4">
            <div className="relative">
              <Search
                className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-ink-subtle"
                aria-hidden="true"
              />
              <input
                type="search"
                aria-label="Semantic search query"
                placeholder="Search across documents, ticket resolutions, and incidents..."
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                  if (errorMessage) setErrorMessage(null);
                }}
                className="h-10 w-full rounded-lg border border-line bg-surface pr-3.5 pl-9 text-sm text-ink placeholder:text-ink-subtle transition-colors hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              />
            </div>

            <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
              <div className="flex flex-wrap items-center gap-4">
                <fieldset className="flex flex-wrap items-center gap-2">
                  <legend className="mb-1 text-xs font-medium text-ink-secondary">
                    Source types (all if unchecked)
                  </legend>
                  {KNOWLEDGE_SOURCE_OPTIONS.map((option) => {
                    const checked = selectedSources.includes(option.value);
                    return (
                      <label
                        key={option.value}
                        className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-line bg-canvas/60 px-2.5 py-1.5 text-xs text-ink-secondary hover:border-line-strong"
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleSource(option.value)}
                          className="accent-accent"
                        />
                        <span>{option.label}</span>
                      </label>
                    );
                  })}
                </fieldset>

                <label className="flex flex-col gap-1 text-xs font-medium text-ink-secondary">
                  <span>Top-K</span>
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
                    className="h-9 w-20 rounded-lg border border-line bg-surface px-2.5 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </label>

                <label className="flex flex-col gap-1 text-xs font-medium text-ink-secondary">
                  <span>Min similarity</span>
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
                    className="h-9 w-24 rounded-lg border border-line bg-surface px-2.5 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </label>
              </div>

              <Button
                type="submit"
                size="sm"
                isLoading={loading}
                leftIcon={<Search className="h-3.5 w-3.5" />}
              >
                Search Chunks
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

      {response && (
        <Card>
          <CardHeader
            title={`Retrieved Chunks (${response.result_count})`}
            description={`Ranked by cosine similarity for "${response.query}"`}
          />
          <CardContent className="pt-0">
            {response.results.length === 0 ? (
              <EmptyState
                icon={<Search className="h-5 w-5" aria-hidden="true" />}
                title="No matching chunks found"
                description="Try lowering the minimum similarity threshold or indexing more documents, resolved tickets, or incidents."
              />
            ) : (
              <div className="space-y-3">
                {response.results.map((item) => {
                  const pct = Math.max(0, Math.min(100, item.similarity_score * 100));
                  return (
                    <div
                      key={item.id}
                      className="rounded-lg border border-line bg-surface p-3.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge variant={sourceTypeBadgeVariant(item.source_type)}>
                            {formatLabel(item.source_type)}
                          </Badge>
                          <span className="font-mono text-[11px] text-ink-muted">
                            Source #{item.source_id ?? "n/a"} · Chunk #{item.chunk_index}
                          </span>
                        </div>
                        <span className="font-mono text-[11px] font-semibold text-ink tabular-nums">
                          {item.similarity_score.toFixed(4)}
                        </span>
                      </div>
                      <div className="mt-2">
                        <SvgProgressBar
                          percentage={pct}
                          color="#0d9488"
                          label={`Chunk ${item.id} similarity`}
                        />
                      </div>
                      <p className="mt-2.5 text-xs leading-relaxed text-ink-secondary">
                        {item.content}
                      </p>
                    </div>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
