import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { parseHashRoute, routeToHash } from "../types/navigation";

vi.mock("../api/proposals", () => ({
  listProposals: vi.fn().mockResolvedValue({
    items: [],
    total: 0,
    limit: 30,
    offset: 0,
  }),
  getProposal: vi.fn(),
  ingestProposal: vi.fn(),
}));

describe("WorkspaceNavigation (7 routes, hash persistence & drawer close)", () => {
  beforeEach(() => {
    window.location.hash = "#/proposals";
  });

  it("parses valid and invalid hashes predictably", () => {
    expect(parseHashRoute("#/novelty")).toBe("novelty");
    expect(parseHashRoute("#/knowledge-graph")).toBe("knowledge-graph");
    expect(parseHashRoute("#/clearance")).toBe("clearance");
    expect(parseHashRoute("#/live-review")).toBe("live-review");
    expect(parseHashRoute("#/audit")).toBe("audit");
    expect(parseHashRoute("#/settings")).toBe("settings");
    expect(parseHashRoute("#/unknown-route")).toBe("proposals");
    expect(parseHashRoute("")).toBe("proposals");
    expect(routeToHash("settings")).toBe("#/settings");
  });

  it("switches across all 7 sidebar routes, updates aria-current and hash, and updates utility bar actions", async () => {
    render(<App />);

    // Default route is Proposals
    const proposalsBtn = screen.getByRole("button", { name: "Proposals" });
    expect(proposalsBtn).toHaveAttribute("aria-current", "page");
    expect(
      screen.getByRole("button", { name: "Export DNA JSON" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Upload Proposal" })
    ).toBeInTheDocument();

    const secondaryChecks: Array<{
      buttonName: string;
      expectedHash: string;
      headingText: string;
    }> = [
      {
        buttonName: "Novelty & Similarity",
        expectedHash: "#/novelty",
        headingText: "Novelty & Similarity",
      },
      {
        buttonName: "Knowledge Graph & Idea Space",
        expectedHash: "#/knowledge-graph",
        headingText: "Knowledge Graph & Idea Space",
      },
      {
        buttonName: "Pitch & IP Clearance",
        expectedHash: "#/clearance",
        headingText: "Pitch & IP Clearance",
      },
      {
        buttonName: "Live Review & Calibration",
        expectedHash: "#/live-review",
        headingText: "Live Review & Calibration",
      },
      {
        buttonName: "Audit & Benchmarks",
        expectedHash: "#/audit",
        headingText: "Audit & Benchmarks",
      },
      {
        buttonName: "Settings",
        expectedHash: "#/settings",
        headingText: "Settings",
      },
    ];

    for (const check of secondaryChecks) {
      const navButton = screen.getByRole("button", { name: check.buttonName });
      fireEvent.click(navButton);

      expect(navButton).toHaveAttribute("aria-current", "page");
      expect(window.location.hash).toBe(check.expectedHash);
      expect(
        screen.getByRole("heading", { level: 1, name: check.headingText })
      ).toBeInTheDocument();
      expect(
        screen.getByRole("button", { name: "Return to Proposals" })
      ).toBeInTheDocument();
    }

    // SettingsView uses distinct #settings-tenant-input and stays synced with #tenant-input
    expect(document.querySelectorAll("#tenant-input")).toHaveLength(1);
    const settingsTenantInput = screen.getByLabelText(
      "Active Tenant Identifier (X-Tenant-ID)"
    ) as HTMLInputElement;
    expect(settingsTenantInput.id).toBe("settings-tenant-input");
    fireEvent.change(settingsTenantInput, { target: { value: "se-dept" } });
    expect(
      (document.querySelector("#tenant-input") as HTMLInputElement).value
    ).toBe("se-dept");

    // Clicking Return to Proposals navigates back to Proposals
    fireEvent.click(
      screen.getByRole("button", { name: "Return to Proposals" })
    );
    expect(window.location.hash).toBe("#/proposals");
    expect(
      screen.getByRole("button", { name: "Proposals" })
    ).toHaveAttribute("aria-current", "page");
  });

  it("closes the mobile hamburger drawer on route selection and responds to hashchange (Back/Forward)", async () => {
    render(<App />);

    const menuButton = screen.getByRole("button", {
      name: "Open workspace navigation",
    });
    fireEvent.click(menuButton);
    expect(menuButton).toHaveAttribute("aria-expanded", "true");

    // Selecting a route inside the open drawer closes it
    fireEvent.click(
      screen.getByRole("button", { name: "Novelty & Similarity" })
    );
    expect(menuButton).toHaveAttribute("aria-expanded", "false");
    expect(
      screen.getByRole("heading", { level: 1, name: "Novelty & Similarity" })
    ).toBeInTheDocument();

    // Simulate browser Back/Forward via hashchange
    window.location.hash = "#/audit";
    fireEvent(window, new HashChangeEvent("hashchange"));

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { level: 1, name: "Audit & Benchmarks" })
      ).toBeInTheDocument();
    });
  });
});
