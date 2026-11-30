import { Platform } from "react-native";

import type { ChatResponse, DocumentInfo, HealthInfo, TaskInfo } from "@/src/types";

const fallback = Platform.OS === "android" ? "http://10.0.2.2:8000" : "http://localhost:8000";

export const API_URL = (process.env.EXPO_PUBLIC_API_URL || fallback).replace(/\/$/, "");
export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;

function apiEndpoint(path: string) {
  if (!__DEV__ && !API_URL.startsWith("https://")) {
    throw new Error("This build requires an HTTPS API URL. Configure EXPO_PUBLIC_API_URL when building the app.");
  }
  return API_URL + path;
}

export type PickedFile = {
  uri: string;
  name: string;
  mimeType?: string | null;
  file?: File;
  size?: number;
};

export async function getHealth(): Promise<HealthInfo> {
  return readJson<HealthInfo>(await request("/health"));
}

export async function listDocuments(): Promise<DocumentInfo[]> {
  return (await readJson<{ documents: DocumentInfo[] }>(await request("/documents"))).documents;
}

export async function listTasks(): Promise<TaskInfo[]> {
  return (await readJson<{ tasks: TaskInfo[] }>(await request("/tasks"))).tasks;
}

export async function sendMessage(message: string): Promise<ChatResponse> {
  return readJson<ChatResponse>(await request("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  }, 180_000));
}

export function uploadDocument(
  file: PickedFile,
  { onProgress, onTransferComplete }: { onProgress: (ratio: number) => void; onTransferComplete: () => void },
): Promise<DocumentInfo> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", apiEndpoint("/upload"));
    xhr.timeout = 240_000;
    xhr.onload = () => {
      let payload: unknown;
      try { payload = JSON.parse(xhr.responseText); } catch { payload = null; }
      if (xhr.status >= 200 && xhr.status < 300 && payload) {
        resolve(payload as DocumentInfo);
      } else {
        reject(new Error(errorMessage(payload, "The upload could not be completed.")));
      }
    };
    xhr.onerror = () => reject(new Error("The app couldn’t reach the server to upload the file."));
    xhr.onabort = () => reject(new Error("The upload was interrupted."));
    xhr.ontimeout = () => reject(new Error("The upload timed out. Refresh the Library to check whether it was indexed."));
    xhr.upload.onprogress = (event) => {
      if (!event.lengthComputable || event.total <= 0) return;
      const ratio = Math.min(1, event.loaded / event.total);
      onProgress(ratio);
      // React Native reports upload progress but may not emit upload.onload.
      if (ratio === 1) onTransferComplete();
    };
    xhr.upload.onload = onTransferComplete;
    const body = new FormData();
    if (file.file) {
      body.append("file", file.file, file.name);
    } else {
      body.append("file", { uri: file.uri, name: file.name, type: file.mimeType || "application/octet-stream" } as unknown as Blob);
    }
    xhr.send(body);
  });
}

async function request(path: string, init?: RequestInit, timeout = 20_000): Promise<Response> {
  const url = apiEndpoint(path);
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch {
    if (controller.signal.aborted) throw new Error("The server took too long to respond.");
    throw new Error("The app couldn’t reach the server. Check your connection and try again.");
  } finally {
    clearTimeout(timer);
  }
}

async function readJson<T>(response: Response): Promise<T> {
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) throw new Error(errorMessage(payload, "The request failed (" + response.status + ")."));
  if (payload === null) throw new Error("The server returned an unreadable response.");
  return payload as T;
}

function errorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") return fallback;
  const detail = (payload as { detail?: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const first = detail[0] as { msg?: string } | undefined;
    if (first?.msg) return first.msg;
  }
  return fallback;
}
