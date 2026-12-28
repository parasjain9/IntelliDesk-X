import { useCallback, useEffect, useState } from "react";

import { incidentsApi } from "@/api/incidentsApi";
import { systemApi } from "@/api/systemApi";
import { ticketsApi } from "@/api/ticketsApi";
import type { ApiError, HealthResponse } from "@/types/api";
import type { UserRole } from "@/types/auth";
import type { IncidentResponse } from "@/types/incident";
import type { TicketResponse } from "@/types/ticket";

export type LoadStatus = "loading" | "ready" | "error" | "forbidden";

export interface OverviewDataState {
  health: {
    status: LoadStatus;
    data: HealthResponse | null;
    error: string | null;
  };
  tickets: {
    status: LoadStatus;
    data: TicketResponse[];
    error: string | null;
  };
  incidents: {
    status: LoadStatus;
    data: IncidentResponse[];
    error: string | null;
  };
  lastUpdated: Date | null;
  isRefreshing: boolean;
  refresh: () => void;
}

const SAMPLE_LIMIT = 100;

export function useOverviewData(role: UserRole | undefined): OverviewDataState {
  const canAccessIncidents = role === "agent" || role === "admin";

  const [health, setHealth] = useState<OverviewDataState["health"]>({
    status: "loading",
    data: null,
    error: null,
  });
  const [tickets, setTickets] = useState<OverviewDataState["tickets"]>({
    status: "loading",
    data: [],
    error: null,
  });
  const [incidents, setIncidents] = useState<OverviewDataState["incidents"]>({
    status: canAccessIncidents ? "loading" : "forbidden",
    data: [],
    error: null,
  });
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);

  const loadAll = useCallback(async () => {
    setIsRefreshing(true);

    const healthPromise = systemApi
      .getHealth()
      .then((data) => {
        setHealth({ status: "ready", data, error: null });
      })
      .catch((err: ApiError) => {
        setHealth({ status: "error", data: null, error: err.message });
      });

    const ticketsPromise = ticketsApi
      .list({ skip: 0, limit: SAMPLE_LIMIT })
      .then((data) => {
        setTickets({ status: "ready", data, error: null });
      })
      .catch((err: ApiError) => {
        setTickets({
          status: err.status === 403 ? "forbidden" : "error",
          data: [],
          error: err.message,
        });
      });

    const incidentsPromise = canAccessIncidents
      ? incidentsApi
          .list({ skip: 0, limit: SAMPLE_LIMIT })
          .then((data) => {
            setIncidents({ status: "ready", data, error: null });
          })
          .catch((err: ApiError) => {
            setIncidents({
              status: err.status === 403 ? "forbidden" : "error",
              data: [],
              error: err.message,
            });
          })
      : Promise.resolve().then(() => {
          setIncidents({
            status: "forbidden",
            data: [],
            error: "Incident records are restricted to support agents and administrators.",
          });
        });

    await Promise.allSettled([healthPromise, ticketsPromise, incidentsPromise]);
    setLastUpdated(new Date());
    setIsRefreshing(false);
  }, [canAccessIncidents]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  return {
    health,
    tickets,
    incidents,
    lastUpdated,
    isRefreshing,
    refresh: () => {
      void loadAll();
    },
  };
}
