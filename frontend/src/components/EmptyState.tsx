import React from "react";

interface EmptyStateProps {
  icon: React.ReactNode;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  secondaryActionLabel?: string;
  onSecondaryAction?: () => void;
}

export function EmptyState({
  icon,
  title,
  description,
  actionLabel,
  onAction,
  secondaryActionLabel,
  onSecondaryAction,
}: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-[#DEDCD3] bg-white px-6 py-12 text-center">
      <div className="flex h-11 w-11 items-center justify-center rounded-lg border border-[#DEDCD3] bg-[#F5F2EA] text-[#193B32]">
        {icon}
      </div>
      <h3 className="mt-4 font-display text-base font-semibold text-[#292D29]">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm text-[#5A605A]">{description}</p>
      {(actionLabel || secondaryActionLabel) && (
        <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
          {actionLabel && onAction && (
            <button
              type="button"
              onClick={onAction}
              className="rounded-lg bg-[#193B32] px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[#132E27]"
            >
              {actionLabel}
            </button>
          )}
          {secondaryActionLabel && onSecondaryAction && (
            <button
              type="button"
              onClick={onSecondaryAction}
              className="rounded-lg border border-[#DEDCD3] bg-[#F5F2EA] px-4 py-2 text-sm font-medium text-[#292D29] transition-colors hover:bg-[#EAE7DE]"
            >
              {secondaryActionLabel}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
