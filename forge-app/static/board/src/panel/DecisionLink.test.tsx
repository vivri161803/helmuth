import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { install, invokeRemote, makeDecision } from "../board/boardFixture";

const getContext = vi.fn();

vi.mock("@forge/bridge", async () => {
  const fixture = await import("../board/boardFixture");
  const mock = fixture.bridgeMock();
  return {
    ...mock,
    view: {
      ...mock.view,
      getContext: (...args: unknown[]) => getContext(...args),
    },
  };
});

import { App } from "../App";

function openedAt(location: string) {
  getContext.mockResolvedValue({
    extension: { project: { key: "HELM" }, location },
  });
}

describe("link to a decision", () => {
  beforeEach(() => {
    invokeRemote.mockReset();
    getContext.mockReset();
    install({
      decisions: [
        makeDecision("d1", {
          tile_id: "t-arch",
          slot: 0,
          statement: "Events go through Kafka",
        }),
        makeDecision("d2", {
          tile_id: "t-api",
          slot: 0,
          statement: "PostgreSQL is the primary database",
        }),
      ],
    });
  });
  afterEach(() => {
    cleanup();
  });

  it("opens the panel of the decision named in the page URL", async () => {
    openedAt(
      "https://site.atlassian.net/jira/software/projects/HELM/apps/a/e?decision=d2",
    );
    render(<App />);
    const panel = await screen.findByRole("dialog");
    expect(
      within(panel).getAllByText("PostgreSQL is the primary database").length,
    ).toBeGreaterThan(0);
  });

  it("opens no panel when the URL names no decision", async () => {
    openedAt("https://site.atlassian.net/jira/software/projects/HELM/apps/a/e");
    render(<App />);
    await screen.findAllByTestId("pawn");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("opens no panel when the URL names an unknown decision", async () => {
    openedAt(
      "https://site.atlassian.net/jira/software/projects/HELM/apps/a/e?decision=missing",
    );
    render(<App />);
    await screen.findAllByTestId("pawn");
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
