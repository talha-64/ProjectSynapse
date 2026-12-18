import { useState } from "react";
import infoTealIcon from "../../assets/figma/info-teal.svg";
import type { ProposalDetail } from "../../types/proposal";

interface FeedbackFixture {
  id: string;
  evaluator: string;
  action: string;
  delta: string;
  timestamp: string;
}

const FEEDBACK_LOG: FeedbackFixture[] = [
  {
    id: "fb-1",
    evaluator: "Dr. Tariq Mahmood",
    action: "Confirmed conceptual overlap on semantic retrieval module",
    delta: "+0.05 Semantic weight",
    timestamp: "16 Dec 2026 · 14:20",
  },
  {
    id: "fb-2",
    evaluator: "Ma'am Asima Afzal",
    action: "Dismissed false-positive Jaccard match on common React template",
    delta: "-0.03 Jaccard weight",
    timestamp: "15 Dec 2026 · 11:05",
  },
];

interface LiveReviewViewProps {
  selectedProposal: ProposalDetail | null;
}

export function LiveReviewView({ selectedProposal }: LiveReviewViewProps) {
  const [noveltyWeight, setNoveltyWeight] = useState(35);
  const [feasibilityWeight, setFeasibilityWeight] = useState(25);
  const [architectureWeight, setArchitectureWeight] = useState(25);
  const [domainWeight, setDomainWeight] = useState(15);

  const totalWeight =
    noveltyWeight + feasibilityWeight + architectureWeight + domainWeight;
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
      className="flex h-full min-h-0 w-full flex-col overflow-y-auto overscroll-contain bg-white px-[20px] py-[20px] lg:px-[32px] lg:py-[24px]"
    >
      <div className="mx-auto flex w-full max-w-[1040px] flex-col gap-[20px]">
        <div className="flex flex-col gap-[6px]">
          <p className="text-[12px] font-semibold leading-[20px] text-[#0f766e]">
            Active Learning &amp; Defense Assistant
          </p>
          <h1 className="text-[24px] font-semibold leading-[32px] tracking-[-0.024em] text-[#111827] lg:text-[28px]">
            Live Review &amp; Calibration
          </h1>
          <p className="text-[13px] text-[#4b5563]">
            Calibrate evaluator rubric weights, inspect active-learning human
            overrides, and preview AI defense questions.
          </p>
        </div>

        <div className="flex items-start gap-[10px] rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[12px] py-[10px] text-[12px] leading-[18px] text-[#0f766e]">
          <img
            src={infoTealIcon}
            alt=""
            aria-hidden="true"
            className="mt-[1px] h-[15px] w-[15px] shrink-0"
          />
          <span>
            <strong className="font-semibold">
              Slice 5 Preview · Pending Backend Wiring:
            </strong>{" "}
            Rubric sliders, feedback audit entries, and AI defense prompts use
            local fixtures until Feature Slice 5 WebSocket &amp; active-learning
            endpoints are wired.
          </span>
        </div>

        {/* Evaluator Rubric Weights */}
        <div className="rounded-[8px] border border-[#e5e7eb] bg-white p-[16px]">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-[14px] font-semibold text-[#111827]">
              Evaluator Rubric Weights
            </h2>
            <span
              className={`rounded-[4px] px-[8px] py-[2px] text-[11px] font-semibold ${
                totalWeight === 100
                  ? "bg-[#ecfdf5] text-[#065f46]"
                  : "bg-[#fffbeb] text-[#92400e]"
              }`}
            >
              Total: {totalWeight}%
            </span>
          </div>

          <div className="mt-3 grid grid-cols-1 gap-[16px] sm:grid-cols-2 lg:grid-cols-4">
            <label className="flex flex-col gap-1 text-[12px] text-[#4b5563]">
              <span className="font-medium text-[#111827]">
                Novelty: {noveltyWeight}%
              </span>
              <input
                type="range"
                min={0}
                max={60}
                value={noveltyWeight}
                onChange={(e) => setNoveltyWeight(Number(e.target.value))}
                className="accent-[#0f766e]"
              />
            </label>
            <label className="flex flex-col gap-1 text-[12px] text-[#4b5563]">
              <span className="font-medium text-[#111827]">
                Feasibility: {feasibilityWeight}%
              </span>
              <input
                type="range"
                min={0}
                max={60}
                value={feasibilityWeight}
                onChange={(e) => setFeasibilityWeight(Number(e.target.value))}
                className="accent-[#0f766e]"
              />
            </label>
            <label className="flex flex-col gap-1 text-[12px] text-[#4b5563]">
              <span className="font-medium text-[#111827]">
                Architecture: {architectureWeight}%
              </span>
              <input
                type="range"
                min={0}
                max={60}
                value={architectureWeight}
                onChange={(e) => setArchitectureWeight(Number(e.target.value))}
                className="accent-[#0f766e]"
              />
            </label>
            <label className="flex flex-col gap-1 text-[12px] text-[#4b5563]">
              <span className="font-medium text-[#111827]">
                Domain Impact: {domainWeight}%
              </span>
              <input
                type="range"
                min={0}
                max={60}
                value={domainWeight}
                onChange={(e) => setDomainWeight(Number(e.target.value))}
                className="accent-[#0f766e]"
              />
            </label>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-[16px] lg:grid-cols-2">
          {/* Active-Learning Feedback Log */}
          <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white">
            <div className="border-b border-[#e5e7eb] px-[16px] py-[12px]">
              <h2 className="text-[14px] font-semibold text-[#111827]">
                Active-Learning Feedback Log
              </h2>
            </div>
            <ul className="divide-y divide-[#e5e7eb]">
              {FEEDBACK_LOG.map((entry) => (
                <li key={entry.id} className="px-[16px] py-[12px]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[13px] font-semibold text-[#111827]">
                      {entry.evaluator}
                    </span>
                    <span className="rounded-[4px] bg-[#fafafa] px-[6px] py-[2px] text-[11px] font-medium text-[#0f766e]">
                      {entry.delta}
                    </span>
                  </div>
                  <p className="mt-1 text-[12px] text-[#4b5563]">
                    {entry.action}
                  </p>
                  <p className="mt-1 text-[11px] text-[#6b7280]">
                    {entry.timestamp}
                  </p>
                </li>
              ))}
            </ul>
          </div>

          {/* Live Q&A Prompt Preview */}
          <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white">
            <div className="border-b border-[#e5e7eb] px-[16px] py-[12px]">
              <h2 className="text-[14px] font-semibold text-[#111827]">
                AI Live Defense Q&amp;A Preview
              </h2>
            </div>
            <ol className="divide-y divide-[#e5e7eb]">
              {sampleQuestions.map((question, idx) => (
                <li
                  key={idx}
                  className="flex items-start gap-[10px] px-[16px] py-[12px] text-[13px] leading-[18px] text-[#4b5563]"
                >
                  <span className="w-[18px] shrink-0 text-[12px] font-semibold text-[#111827]">
                    {idx + 1}.
                  </span>
                  <span>{question}</span>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </div>
    </section>
  );
}
