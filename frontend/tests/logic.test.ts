import { describe, expect, it, vi } from "vitest";

import { safeNext } from "@/components/features/auth/AuthForm";
import { checkFile } from "@/components/features/sources/SourcesTab";
import { questionsMessage } from "@/components/features/spec/IssuesTab";
import { compareRequirements } from "@/components/features/spec/RequirementsTab";
import type { Question, Requirement } from "@/lib/api/types";
import { formatPkt, pluralize, timeAgo } from "@/lib/utils";

vi.mock("@/lib/supabase/client", () => ({ accessToken: async () => "jwt-token", supabaseBrowser: () => ({}) }));

describe("safeNext (open-redirect guard)", () => {
  it("keeps same-site paths and rejects everything else", () => {
    expect(safeNext("/projects/abc?tab=issues")).toBe("/projects/abc?tab=issues");
    expect(safeNext("//evil.com")).toBe("/projects");
    expect(safeNext("/\\evil.com")).toBe("/projects");
    expect(safeNext("https://evil.com")).toBe("/projects");
    expect(safeNext(null)).toBe("/projects");
  });
});

describe("checkFile", () => {
  const file = (name: string) => new File([new Uint8Array(1)], name, { type: "" });
  it("accepts documents and voice notes within limits", () => {
    expect(checkFile(file("brief.PDF"))).toBeNull();
    expect(checkFile(file("voice.ogg"))).toBeNull();
  });
  it("rejects unsupported types and oversize files", () => {
    expect(checkFile(file("image.png"))).toMatch(/unsupported type/);
    const big = file("brief.pdf");
    Object.defineProperty(big, "size", { value: 11 * 1024 * 1024 });
    expect(checkFile(big)).toMatch(/10 MB/);
  });
});

function req(code: string, extra: Partial<Requirement> = {}): Requirement {
  return { id: code, code, type: "functional", priority: "should", review_status: "draft", ...extra } as Requirement;
}

describe("compareRequirements", () => {
  it("sorts codes by prefix group then number (FR-2 before FR-10)", () => {
    const list = [req("NFR-001"), req("FR-010"), req("CON-001"), req("FR-002")];
    expect(list.sort((a, b) => compareRequirements(a, b, "code")).map((r) => r.code)).toEqual([
      "FR-002",
      "FR-010",
      "NFR-001",
      "CON-001",
    ]);
  });
  it("sorts by MoSCoW priority", () => {
    const list = [req("FR-001", { priority: "wont" }), req("FR-002", { priority: "must" })];
    expect(list.sort((a, b) => compareRequirements(a, b, "priority"))[0].code).toBe("FR-002");
  });
});

describe("questionsMessage", () => {
  it("lists only open questions, high priority first", () => {
    const qs = [
      { id: "1", question: "Low one?", priority: "low", status: "open" },
      { id: "2", question: "Answered?", priority: "high", status: "answered" },
      { id: "3", question: "High one?", priority: "high", status: "open" },
    ] as Question[];
    const msg = questionsMessage("Biryani app", qs);
    expect(msg).toContain("these 2 questions");
    expect(msg.indexOf("High one?")).toBeLessThan(msg.indexOf("Low one?"));
    expect(msg).not.toContain("Answered?");
  });
});

describe("utils", () => {
  it("formats the quota reset in Pakistan time", () => {
    expect(formatPkt("2026-12-09T00:00:00Z")).toMatch(/05:00/);
  });
  it("pluralizes and formats relative times", () => {
    expect(pluralize(1, "story", "stories")).toBe("1 story");
    expect(pluralize(3, "story", "stories")).toBe("3 stories");
    expect(timeAgo(new Date(Date.now() - 5 * 60_000).toISOString())).toBe("5 min ago");
  });
});

describe("apiJson", () => {
  it("sends the bearer token and maps the backend error shape", async () => {
    const { apiJson, ApiError } = await import("@/lib/api/client");
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({ error: { code: "QUOTA_EXCEEDED", message: "Daily AI limit reached", details: { limit: 5 } } }),
        {
          status: 429,
          headers: { "Content-Type": "application/json" },
        },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);
    const err = await apiJson("/projects/x/analyze", { method: "POST", body: { mode: "initial" } }).catch(
      (e: unknown) => e,
    );
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 429, code: "QUOTA_EXCEEDED", details: { limit: 5 } });
    const [url, init] = fetchMock.mock.calls[0] as [URL, RequestInit];
    expect(String(url)).toBe("http://api.test/api/v1/projects/x/analyze");
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer jwt-token");
    vi.unstubAllGlobals();
  });
});
