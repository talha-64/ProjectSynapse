import React from "react";
import dnaMarkIcon from "../../assets/figma/dna-mark.svg";

interface AuthShellProps {
  children: React.ReactNode;
  showFooter?: boolean;
}

export function AuthShell({ children, showFooter = false }: AuthShellProps) {
  return (
    <div className="flex min-h-screen min-h-[100dvh] w-full flex-col bg-[#fafafa] text-[#111827]">
      {/* 64px Entry Header (Figma 19:3 / 19:8 / 21:3) */}
      <header className="flex h-[64px] w-full shrink-0 items-center justify-between border-b border-[#e5e7eb] bg-white px-[20px] sm:px-[40px]">
        <div className="flex items-center gap-[10px]">
          <div className="flex h-[32px] w-[32px] shrink-0 items-center justify-center rounded-[8px] bg-[#111827]">
            <img
              src={dnaMarkIcon}
              alt=""
              aria-hidden="true"
              className="h-[18px] w-[18px]"
            />
          </div>
          <span className="text-[15px] font-semibold leading-[20px] text-[#111827]">
            Project Synapse
          </span>
        </div>
      </header>

      {/* Centered 420px Auth Module */}
      <main className="flex flex-1 flex-col items-center justify-center px-[16px] py-[32px]">
        <div className="flex w-full max-w-[420px] flex-col items-center gap-[24px]">
          <div className="flex flex-col items-center gap-[10px]">
            <div className="flex items-center gap-[10px]">
              <div className="flex h-[32px] w-[32px] shrink-0 items-center justify-center rounded-[8px] bg-[#111827]">
                <img
                  src={dnaMarkIcon}
                  alt=""
                  aria-hidden="true"
                  className="h-[18px] w-[18px]"
                />
              </div>
              <span className="text-[15px] font-semibold leading-[20px] text-[#111827]">
                Project Synapse
              </span>
            </div>
            <p className="text-[12px] font-normal leading-[16px] text-[#4b5563]">
              Proposal Intelligence &amp; Novelty Analysis
            </p>
          </div>

          <div className="w-full rounded-[8px] border border-[#e5e7eb] bg-white p-[28px]">
            {children}
          </div>
        </div>
      </main>

      {showFooter && (
        <footer className="flex h-[56px] w-full shrink-0 items-center justify-center gap-[10px] text-[12px] leading-[16px] text-[#4b5563]">
          <span className="font-medium">Terms</span>
          <span aria-hidden="true">·</span>
          <span className="font-medium">Privacy</span>
          <span aria-hidden="true">·</span>
          <span className="font-medium">Support</span>
        </footer>
      )}
    </div>
  );
}
