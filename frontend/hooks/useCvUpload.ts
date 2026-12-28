"use client";

import { useEffect, useRef, useState } from "react";
import { ALLOWED_CV_MIME_TYPES, CV_TYPE_ERROR_MESSAGE } from "@/lib/cv-upload";

export type CvStatus =
    | { type: "idle" }
    | { type: "checking" }
    | { type: "uploading" }
    | { type: "processing"; filename: string }
    | { type: "success"; filename: string }
    | { type: "error"; message: string };

export function useCvUpload() {
    const [status, setStatus] = useState<CvStatus>({type: "checking"});
    const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

    function stopPolling() {
        if (pollRef.current !== null) {
            clearInterval(pollRef.current);
            pollRef.current = null;
        }
    }

    function startPolling(filename: string) {
        stopPolling();
        pollRef.current = setInterval(async () => {
            try {
                const res = await fetch("/api/cv/status", {cache: "no-store"});
                if (!res.ok) return;
                const data = await res.json();
                if (data.ingestion_status === "completed") {
                    stopPolling();
                    setStatus({type: "success", filename: data.filename ?? filename});
                } else if (data.ingestion_status === "failed") {
                    stopPolling();
                    setStatus({type: "error", message: data.ingestion_error ?? "CV processing failed. Please try again."});
                }
            } catch { /* network blip — keep polling */ }
        }, 2500);
    }

    // Check on mount whether the user already has a CV (and its ingestion state)
    useEffect(() => {
        fetch("/api/cv/status")
            .then((r) => r.json())
            .then((data) => {
                if (!data.has_cv) {
                    setStatus({type: "idle"});
                } else if (data.ingestion_status === "completed") {
                    setStatus({type: "success", filename: data.filename ?? "resume"});
                } else if (data.ingestion_status === "failed") {
                    setStatus({type: "idle"});
                } else {
                    // still processing from a previous session
                    const filename = data.filename ?? "resume";
                    setStatus({type: "processing", filename});
                    startPolling(filename);
                }
            })
            .catch(() => setStatus({type: "idle"}));
        return stopPolling;
    // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    async function upload(file: File) {
        if (!ALLOWED_CV_MIME_TYPES.includes(file.type)) {
            setStatus({type: "error", message: CV_TYPE_ERROR_MESSAGE});
            return;
        }
        if (file.size > 10 * 1024 * 1024) {
            setStatus({
                type: "error",
                message: `File too large (${(file.size / 1024 / 1024).toFixed(1)} MB). Max 10 MB.`,
            });
            return;
        }
        setStatus({type: "uploading"});
        stopPolling();
        const formData = new FormData();
        formData.append("file", file);
        try {
            const res = await fetch("/api/cv/upload", {method: "POST", body: formData});
            const data = await res.json();
            if (!res.ok) {
                setStatus({type: "error", message: data.detail ?? "Upload failed."});
                return;
            }
            // 202 — file saved, ingestion running in background
            setStatus({type: "processing", filename: file.name});
            startPolling(file.name);
        } catch {
            setStatus({type: "error", message: "Upload failed. Please try again."});
        }
    }

    const hasCv = status.type === "success";
    return {status, upload, hasCv};
}
