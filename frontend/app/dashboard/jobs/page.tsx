"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useToast } from "@/components/Toasts";

interface JobItem {
  id: string;
  title: string;
  company: string;
  url: string;
  match_score: number | null;
}

interface JobsResponse {
  page: number;
  total_count: number;
  page_size: number;
  jobs: JobItem[];
}

export default function JobsPage() {
  const toast = useToast();
  const [data, setData] = useState<JobsResponse | null>(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [clearingAll, setClearingAll] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);

  const load = useCallback(async (pageNumber: number) => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(`/api/jobs?page=${pageNumber}&page_size=10`);
      if (!response.ok) {
        const failure = await response.json().catch(() => ({ error: "Failed to load" }));
        setError(failure.error ?? "Failed to load jobs");
        return;
      }
      const json: JobsResponse = await response.json();
      setData(json);
    } catch {
      setError("Could not reach the server");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // Fetching on page change: load() shows the spinner before it awaits
    // eslint-disable-next-line react-hooks/set-state-in-effect
    load(page);
  }, [load, page]);

  async function deleteJob(jobId: string) {
    setDeletingId(jobId);
    try {
      const response = await fetch(`/api/jobs/${jobId}`, { method: "DELETE" });
      if (response.ok || response.status === 204) {
        // Re-fetch current page; if it becomes empty go back one page
        const newPage = data && data.jobs.length === 1 && page > 1 ? page - 1 : page;
        toast("Removed from My Jobs.");
        setPage(newPage);
        await load(newPage);
      } else {
        const failure = await response.json().catch(() => ({ error: "delete_failed" }));
        setError(failure.error ?? "Failed to delete job");
        toast("Could not remove the job.", true);
      }
    } catch {
      setError("Could not reach the server");
      toast("Could not remove the job.", true);
    } finally {
      setDeletingId(null);
    }
  }

  async function clearAllJobs() {
    setClearingAll(true);
    setConfirmClear(false);
    try {
      const response = await fetch("/api/jobs", { method: "DELETE" });
      if (response.ok) {
        toast("My Jobs cleared.");
        setPage(1);
        await load(1);
      } else {
        const failure = await response.json().catch(() => ({ error: "clear_failed" }));
        setError(failure.error ?? "Failed to clear jobs");
      }
    } catch {
      setError("Could not reach the server");
    } finally {
      setClearingAll(false);
    }
  }

  const totalPages = data ? Math.ceil(data.total_count / data.page_size) : 1;
  const hasJobs = data && data.total_count > 0;

  return (
    <div className="wrap history">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2>My Jobs</h2>
          <p className="lead">Every offer your AI team has found, newest first.</p>
        </div>

        {hasJobs &&
          !loading &&
          (confirmClear ? (
            <div className="flex items-center gap-2 shrink-0">
              <span className="muted">Are you sure?</span>
              <button
                type="button"
                className="btn primary"
                onClick={clearAllJobs}
                disabled={clearingAll}
              >
                {clearingAll ? "Clearing…" : "Yes, clear all"}
              </button>
              <button type="button" className="btn" onClick={() => setConfirmClear(false)}>
                Cancel
              </button>
            </div>
          ) : (
            <button type="button" className="btn" onClick={() => setConfirmClear(true)}>
              Clear all
            </button>
          ))}
      </div>

      {error && (
        <div className="hint bad mb-4" role="alert">
          {error}
        </div>
      )}

      {loading && (
        <div>
          <span className="sr-only" role="status">
            Loading…
          </span>
          {[1, 2].map((row) => (
            <div key={row} className="skeleton" aria-hidden="true">
              <i />
              <i />
              <i />
            </div>
          ))}
        </div>
      )}

      {!loading && !error && data && data.jobs.length === 0 && (
        <div className="card step">
          <h2>No jobs yet</h2>
          <p className="lead">Run your first search and every offer lands here.</p>
          <Link href="/dashboard" className="btn primary">
            Go to search
          </Link>
        </div>
      )}

      {!loading && data && data.jobs.length > 0 && (
        <>
          <p className="muted mb-3">
            {data.total_count} position{data.total_count !== 1 ? "s" : ""} total
          </p>

          {data.jobs.map((job) => (
            <article key={job.id} className="card job">
              <div>
                <h4>{job.title}</h4>
                <span className="muted">{job.company}</span>
              </div>
              <div className="score">
                {job.match_score === null ? "—" : `${Math.round(job.match_score * 100)}%`}
              </div>
              {/^https?:\/\//i.test(job.url) && (
                <a className="btn" href={job.url} target="_blank" rel="noopener noreferrer">
                  Open ↗
                </a>
              )}
              <button
                type="button"
                className="btn"
                aria-label={`Remove ${job.title}`}
                disabled={deletingId === job.id}
                onClick={() => deleteJob(job.id)}
              >
                ✕
              </button>
            </article>
          ))}

          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-3 pt-2">
              <button
                type="button"
                className="btn"
                onClick={() => setPage((current) => Math.max(1, current - 1))}
                disabled={page === 1}
              >
                ← Prev
              </button>
              <span className="muted">
                Page {page} of {totalPages}
              </span>
              <button
                type="button"
                className="btn"
                onClick={() => setPage((current) => Math.min(totalPages, current + 1))}
                disabled={page === totalPages}
              >
                Next →
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
