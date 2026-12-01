// Regression tests for the upgraded React UI dependency APIs.
import { describe, expect, it } from "vitest";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { RefreshCw } from "lucide-react";
import { Cell, Legend, Pie, PieChart, Tooltip } from "recharts";

describe("dependency-backed UI components", () => {
  it("renders the accessible refresh action and its Lucide icon", () => {
    const markup = renderToStaticMarkup(createElement(RefreshCw, {
      size: 16,
      "aria-label": "Refresh",
    }));

    expect(markup).toContain("<svg");
    expect(markup).toContain('aria-label="Refresh"');
  });

  it("preserves decorative icon accessibility attributes", () => {
    const markup = renderToStaticMarkup(createElement(RefreshCw, {
      size: 16,
      "aria-hidden": true,
    }));

    expect(markup).toContain('aria-hidden="true"');
  });

  it("renders a populated Recharts pie chart", () => {
    const markup = renderToStaticMarkup(createElement(PieChart, {
      width: 320,
      height: 240,
      children: [
        createElement(Pie, {
          key: "pie",
          data: [{ name: "Positive", value: 3 }],
          dataKey: "value",
          nameKey: "name",
          children: createElement(Cell, { fill: "#16a34a" }),
        }),
        createElement(Tooltip, { key: "tooltip" }),
        createElement(Legend, { key: "legend", verticalAlign: "bottom" }),
      ],
    }));

    expect(markup).toContain("recharts-wrapper");
    expect(markup).toContain('width="320"');
  });
});
