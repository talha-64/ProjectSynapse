import infoTealIcon from "../../assets/figma/info-teal.svg";
import { useAuth } from "../../context/AuthContext";
import type { ProposalDetail } from "../../types/proposal";
import { CalibrationPanel } from "../CalibrationPanel";

interface FeedbackFixture {
  id: string;
  pair: string;
  versus: string;
  decision: "Evolved Lineage" | "Distinct" | "Duplicate Overlap";
  note: string;
  evaluator: string;
  date: string;
}

const RECENT_DECISIONS: FeedbackFixture[] = [
  {
    id: "fb-1",
    pair: "Project Synapse",
    versus: "vs. Smart Thesis Repository",
    decision: "Evolved Lineage",
    note: "Adds section-level Proposal DNA extraction and calibrated multi-factor scoring beyond the archive.",
    evaluator: "Touseef Javaid",
    date: "17 Dec 2026",
  },
  {
    id: "fb-2",
    pair: "GridSight",
    versus: "vs. Campus Energy Monitor",
    decision: "Distinct",
    note: "Forecasts lab demand rather than reporting static meter readings.",
    evaluator: "Touseef Javaid",
    date: "16 Dec 2026",
  },
];

interface LiveReviewViewProps {
  selectedProposal: ProposalDetail | null;
  onCalibrationApplied?: () => void;
}

export function LiveReviewView({
  selectedProposal,
  onCalibrationApplied,
}: LiveReviewViewProps) {
  const { activeWorkspace } = useAuth();
  const canEditCalibration =
    activeWorkspace?.role === "faculty_evaluator" ||
    activeWorkspace?.role === "tenant_admin";

  const focusTitle =
    selectedProposal?.dna?.title ||
    selectedProposal?.original_filename ||
    "Project Synapse";

  const sampleQuestions = [
    `How does ${focusTitle} prevent false-positive similarity flags when two teams share FastAPI and React?`,
    `What tenant isolation guarantees enforce separation across department archives in PostgreSQL and MinIO?`,
    `Which measurable benchmark validates that Proposal DNA extraction outperforms keyword search?`,
  ];

  return (
    <section
      aria-label="Live Review & Calibration"
      className="flex h-full min-h-0 w-full flex-col overflow-y-auto overscroll-contain bg-[#fafafa] px-[20px] py-[20px] lg:px-[32px] lg:py-[24px]"
    >
      <div className="mx-auto flex w-full max-w-[1140px] flex-col gap-[20px]">
        <div className="flex flex-col gap-[4px]">
          <p className="text-[12px] font-semibold leading-[18px] text-[#0f766e]">
            Similarity Calibration &amp; Defense Assistant
          </p>
          <h1 className="text-[24px] font-semibold leading-[32px] tracking-[-0.024em] text-[#111827] lg:text-[28px]">
            Live Review &amp; Calibration
          </h1>
          <p className="text-[13px] text-[#4b5563]">
            Calibrate workspace 5-factor similarity weights (live PostgreSQL
            replay) and preview Slice 5 AI defense questions.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-[16px] lg:grid-cols-12">
          {/* Left Column: Calibration Panel (Live Slice 2) */}
          <div className="lg:col-span-7">
            <CalibrationPanel
              canEdit={canEditCalibration}
              onApplied={() => onCalibrationApplied?.()}
            />
          </div>

          {/* Right Column: Recent Decisions & Slice 5 Q&A Preview */}
          <div className="flex flex-col gap-[16px] lg:col-span-5">
            <div className="flex items-start gap-[10px] rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[12px] py-[10px] text-[12px] leading-[18px] text-[#0f766e]">
              <img
                src={infoTealIcon}
                alt=""
                aria-hidden="true"
                className="mt-[1px] h-[15px] w-[15px] shrink-0"
              />
              <span>
                <strong className="font-semibold">
                  Calibration is Live (Slice 2); Defense Q&amp;A is Slice 5
                  Preview:
                </strong>{" "}
                Weight drafts, validation, and workspace replay persist to
                PostgreSQL. Live WebSocket Q&amp;A prompts remain local previews
                until Feature Slice 5.
              </span>
            </div>

            <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white">
              <div className="border-b border-[#e5e7eb] px-[16px] py-[12px]">
                <h2 className="text-[14px] font-semibold text-[#111827]">
                  Faculty Calibration Decisions
                </h2>
              </div>
              <ul className="divide-y divide-[#e5e7eb]">
                {RECENT_DECISIONS.map((entry) => (
                  <li key={entry.id} className="px-[16px] py-[12px]">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <p className="text-[13px] font-semibold text-[#111827]">
                          {entry.pair}
                        </p>
                        <p className="text-[11px] text-[#4b5563]">
                          {entry.versus}
                        </p>
                      </div>
                      <span
                        className={`rounded-[4px] px-[7px] py-[2px] text-[11px] font-medium ${
                          entry.decision === "Evolved Lineage"
                            ? "border border-[#99f6e4] bg-[#f0fdfa] text-[#0f766e]"
                            : "bg-[#f3f4f6] text-[#4b5563]"
                        }`}
                      >
                        {entry.decision}
                      </span>
                    </div>
                    <p className="mt-[6px] text-[12px] text-[#111827]">
                      {entry.note}
                    </p>
                    <p className="mt-[4px] text-[11px] text-[#4b5563]">
                      {entry.evaluator} · {entry.date}
                    </p>
                  </li>
                ))}
              </ul>
            </div>

            <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white">
              <div className="border-b border-[#e5e7eb] px-[16px] py-[12px]">
                <h2 className="text-[14px] font-semibold text-[#111827]">
                  AI Live Defense Q&amp;A Preview (Slice 5)
                </h2>
              </div>
              <ol className="divide-y divide-[#e5e7eb]">
                {sampleQuestions.map((question, idx) => (
                  <li
                    key={idx}
                    className="flex items-start gap-[10px] px-[16px] py-[12px] text-[12px] leading-[18px] text-[#4b5563]"
                  >
                    <span className="w-[18px] shrink-0 font-semibold tabular-nums text-[#111827]">
                      {idx + 1}.
                    </span>
                    <span>{question}</span>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
