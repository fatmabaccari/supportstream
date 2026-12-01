// Regression tests for: lucide-react, recharts, and @types/react upgrades.
import { describe, expect, it } from "vitest";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import Header from "./Header.jsx";
import SentimentChart from "./SentimentChart.jsx";

describe("dependency-backed UI components", () => {
  it("renders the accessible refresh action and its Lucide icon", () => {
    const markup = renderToStaticMarkup(
      createElement(Header, {
        lastUpdate: new Date("2026-01-02T03:04:05Z"),
        refreshing: false,
        onRefresh: () => {},
      }),
    );

    expect(markup).toContain('aria-label="Rafraîchir les données"');
    expect(markup).toContain("<svg");
  });

  it("shows the empty state when sentiment counts are all zero", () => {
    const markup = renderToStaticMarkup(
      createElement(SentimentChart, {
        counts: { negative: 0, neutral: 0, positive: 0 },
      }),
    );

    expect(markup).toContain("Aucune donnée.");
  });

  it("renders the populated sentiment chart without the empty state", () => {
    const markup = renderToStaticMarkup(
      createElement(SentimentChart, {
        counts: { negative: 0, neutral: 0, positive: 3 },
      }),
    );

    expect(markup).toContain("Répartition des sentiments");
    expect(markup).not.toContain("Aucune donnée.");
  });
});
