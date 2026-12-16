import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProposalUploadZone } from "../components/ProposalUploadZone";

describe("ProposalUploadZone", () => {
  it("rejects unsupported file extensions client-side", async () => {
    const onUpload = vi.fn().mockResolvedValue(undefined);
    render(<ProposalUploadZone isUploading={false} onUpload={onUpload} />);

    const input = screen.getByTestId("proposal-file-input") as HTMLInputElement;
    const badFile = new File(["plain text"], "notes.txt", { type: "text/plain" });

    fireEvent.change(input, { target: { files: [badFile] } });

    expect(await screen.findByRole("alert")).toHaveTextContent(
      'Unsupported file "notes.txt"'
    );
    expect(onUpload).not.toHaveBeenCalled();
  });

  it("calls onUpload when a valid PDF is selected", async () => {
    const onUpload = vi.fn().mockResolvedValue(undefined);
    render(<ProposalUploadZone isUploading={false} onUpload={onUpload} />);

    const input = screen.getByTestId("proposal-file-input") as HTMLInputElement;
    const pdfFile = new File(["%PDF-1.4 mock"], "fyp.pdf", {
      type: "application/pdf",
    });

    fireEvent.change(input, { target: { files: [pdfFile] } });

    await waitFor(() => {
      expect(onUpload).toHaveBeenCalledTimes(1);
      expect(onUpload).toHaveBeenCalledWith(pdfFile);
    });
  });
});
