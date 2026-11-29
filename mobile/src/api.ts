import { Platform } from "react-native";

import type { ChatResponse, DocumentInfo, HealthInfo, TaskInfo } from "@/src/types";

const fallback = Platform.OS === "android" ? "http://10.0.2.2:8000" : "http://localhost:8000";

export const API_URL = (process.env.EXPO_PUBLIC_API_URL || fallback).replace(/\/$/, "");

export type PickedFile = {
  uri: string;
  name: string;
  mimeType?: string | null;
  file?: File;
};

export async function getHealth(): Promise<HealthInfo> {
  return readJson<HealthInfo>(await request("/health"));
}

export async function listDocuments(): Promise<DocumentInfo[]> {
  const body = await readJson<{ documents: DocumentInfo[] }>(await request("/documents"));
  return body.documents;
}

export async function listTasks(): Promise<TaskInfo[]> {
  const body = await readJson<{ tasks: TaskInfo[] }>(await request("/tasks"));
  return body.tasks;
}

export async function sendMessage(message: string): Promise<ChatResponse> {
  const response = await request("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  return readJson<ChatResponse>(response);
}

export function uploadDocument(file: PickedFile, onProgress: (ratio: number) => void): Promise<DocumentInfo> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_URL}/upload`);
    xhr.onload = () => {
      let payload: unknown = null;
      try {
        payload = JSON.parse(xhr.responseText);
      } catch {
        payload = null;
      }
      if (xhr.status >= 200 && xhr.status < 300 && payload) {
        resolve(payload as DocumentInfo);
        return;
      }
      reject(new Error(errorMessage(payload, `Upload failed (${xhr.status})`)));
    };
    xhr.onerror = () => reject(new Error("Could not reach the server"));
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total > 0) {
        onProgress(event.loaded / event.total);
      }
    };
    const body = new FormData();
    if (file.file) {
      body.append("file", file.file, file.name);
    } else {
      body.append("file", {
        uri: file.uri,
        name: file.name,
        type: file.mimeType || "application/octet-stream",
      } as unknown as Blob);
    }
    xhr.send(body);
  });
}

async function request(path: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new Error("Could not reach the server");
  }
}

async function readJson<T>(response: Response): Promise<T> {
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(errorMessage(payload, `Request failed (${response.status})`));
  }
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
