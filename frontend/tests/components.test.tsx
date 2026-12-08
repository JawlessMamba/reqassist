import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import * as React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AnalysisProgress } from "@/components/features/analysis/AnalysisProgress";
import { CriteriaEditor, useAutosave } from "@/components/features/spec/shared";
import { Button } from "@/components/ui/button";
import type { Criterion, Run } from "@/lib/api/types";

afterEach(() => vi.useRealTimers());

const baseRun: Run = {
  id: "r1",
  project_id: "p1",
  version: 2,
  mode: "initial",
  status: "running",
  stage: "quality",
  provider: null,
  models: [],
  prompt_versions: {},
  tokens_in: 0,
  tokens_out: 0,
  llm_calls: 0,
  latency_ms: null,
  stage_timings: { reading: 100, extracting: 3000, classifying: 1500 },
  counts: {},
  error: null,
  error_code: null,
  started_at: new Date().toISOString(),
  finished_at: null,
  created_at: new Date().toISOString(),
};

describe("AnalysisProgress", () => {
  it("marks finished stages done and the current one in progress", () => {
    render(<AnalysisProgress run={baseRun} onRetry={() => {}} onDismiss={() => {}} />);
    expect(screen.getAllByText(/\(done\)/)).toHaveLength(3);
    expect(screen.getByText(/\(in progress\)/).closest("li")).toHaveTextContent("Checking quality");
  });

  it("shows the failure reason and Try again on a failed run", async () => {
    const onRetry = vi.fn();
    render(
      <AnalysisProgress
        run={{ ...baseRun, status: "failed", stage: "stories", error: "The AI provider is busy.", latency_ms: 40_000 }}
        onRetry={onRetry}
        onDismiss={() => {}}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("The AI provider is busy.");
    expect(screen.getByText(/\(failed\)/).closest("li")).toHaveTextContent("Writing stories");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledOnce();
  });
});

describe("Button", () => {
  it("is disabled and busy while loading", () => {
    render(<Button loading>Save</Button>);
    const btn = screen.getByRole("button");
    expect(btn).toBeDisabled();
    expect(btn).toHaveAttribute("aria-busy", "true");
  });
});

describe("CriteriaEditor", () => {
  it("adds and edits Given/When/Then rows", async () => {
    function Harness() {
      const [v, setV] = React.useState<Criterion[]>([]);
      return (
        <>
          <CriteriaEditor value={v} onChange={setV} />
          <output data-testid="out">{JSON.stringify(v)}</output>
        </>
      );
    }
    render(<Harness />);
    await userEvent.click(screen.getByRole("button", { name: /add criterion/i }));
    await userEvent.type(screen.getByLabelText("Criterion 1 given"), "a cart");
    expect(screen.getByTestId("out")).toHaveTextContent('"given":"a cart"');
  });
});

describe("useAutosave", () => {
  it("saves once, 1 s after the last change", async () => {
    vi.useFakeTimers();
    const save = vi.fn().mockResolvedValue(undefined);
    function Harness() {
      const [v, setV] = React.useState("a");
      const { state } = useAutosave(v, save);
      return (
        <>
          <input aria-label="v" value={v} onChange={(e) => setV(e.target.value)} />
          <span data-testid="state">{state}</span>
        </>
      );
    }
    render(<Harness />);
    const input = screen.getByLabelText("v");
    for (const value of ["ab", "abc"]) {
      act(() => {
        input.focus();
      });
      // fire change events directly: userEvent + fake timers is slow
      await act(async () => {
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(input, value);
        input.dispatchEvent(new Event("input", { bubbles: true }));
      });
      await act(async () => {
        vi.advanceTimersByTime(500);
      });
    }
    expect(save).not.toHaveBeenCalled();
    expect(screen.getByTestId("state")).toHaveTextContent("pending");
    await act(async () => {
      vi.advanceTimersByTime(1000);
    });
    expect(save).toHaveBeenCalledOnce();
    expect(save).toHaveBeenCalledWith("abc");
  });
});
