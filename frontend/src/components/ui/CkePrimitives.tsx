import type { ReactNode } from 'react';
import { AlertCircle, RefreshCw } from 'lucide-react';
import type { CKEState, ServiceStatus } from '../../types/mnemo';
import { CKE_META, SERVICE_STATUS_META } from '../../utils/format';

export function CkeStateLabel({
  state,
  compact = false,
}: {
  state: CKEState;
  compact?: boolean;
}) {
  const meta = CKE_META[state];
  return (
    <span
      className={`inline-flex items-center gap-1.5 font-medium whitespace-nowrap shrink-0 ${
        compact ? 'text-xs' : 'text-[13px]'
      }`}
      style={{ color: meta.color }}
      title={meta.description}
    >
      <span aria-hidden="true" className="text-[10px] leading-none">
        {meta.glyph}
      </span>
      <span>{meta.label}</span>
    </span>
  );
}

export function ServiceStatusLabel({
  status,
  compact = false,
}: {
  status: ServiceStatus;
  compact?: boolean;
}) {
  const meta = SERVICE_STATUS_META[status];
  return (
    <span
      className={`inline-flex items-center gap-1.5 font-medium whitespace-nowrap shrink-0 ${
        compact ? 'text-xs' : 'text-[13px]'
      }`}
      style={{ color: meta.color }}
    >
      <span aria-hidden="true" className="text-[10px] leading-none">
        {meta.glyph}
      </span>
      <span>{meta.label}</span>
    </span>
  );
}

export function MnemoLogoMark({ size = 24 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 28 28"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className="shrink-0"
    >
      <rect x="2" y="2" width="24" height="24" rx="4" stroke="#171A22" strokeWidth="1.5" fill="#FFFFFF" />
      <circle cx="9.5" cy="10" r="2.2" fill="#315EBD" />
      <circle cx="18.5" cy="9.5" r="2.2" fill="#26966D" />
      <circle cx="14" cy="18.5" r="2.2" fill="#C28B36" />
      <path d="M11.3 10.6L16.4 9.8M10.4 11.9L13.1 16.6M17.5 11.4L14.9 16.6" stroke="#626B78" strokeWidth="1.3" />
    </svg>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
  breadcrumb,
}: {
  title: string;
  subtitle: string;
  actions?: ReactNode;
  breadcrumb?: string;
}) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between pb-5 border-b border-[#E6E9EF]">
      <div className="min-w-0">
        {breadcrumb && (
          <p className="text-xs font-mono text-[#929AA6] mb-1 truncate">{breadcrumb}</p>
        )}
        <h1 className="text-2xl font-semibold tracking-tight text-[#171A22]">{title}</h1>
        <p className="text-sm text-[#626B78] mt-1">{subtitle}</p>
      </div>
      {actions && <div className="flex items-center gap-2.5 flex-wrap shrink-0">{actions}</div>}
    </div>
  );
}

export function DemonstrationNotice({
  message,
  compact = false,
}: {
  message?: string;
  compact?: boolean;
}) {
  return (
    <div
      role="status"
      className={`flex items-center justify-between gap-3 bg-[#F0F2F5] border border-[#E6E9EF] rounded-md text-[#626B78] ${
        compact ? 'px-3 py-1.5 text-xs' : 'px-4 py-2.5 text-xs'
      }`}
    >
      <div className="flex items-center gap-2 min-w-0">
        <span className="font-mono font-medium text-[#171A22] whitespace-nowrap shrink-0">
          Demonstration Dataset
        </span>
        <span aria-hidden="true" className="text-[#929AA6]">
          ·
        </span>
        <span className="truncate">
          {message ||
            'Serving local MNEMO Studio demonstration fixtures via /api/v1. Set VITE_MNEMO_API_BASE_URL to connect an external FastAPI + Neo4j runtime.'}
        </span>
      </div>
    </div>
  );
}

export function LoadingBlock({ rows = 4 }: { rows?: number }) {
  return (
    <div className="space-y-3 py-4" aria-busy="true" aria-label="Loading data">
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="h-10 bg-[#F0F2F5] rounded-sm animate-pulse border border-[#E6E9EF]"
        />
      ))}
    </div>
  );
}

export function ErrorBlock({
  title = 'Unable to retrieve backend data',
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="bg-white border border-[#E6E9EF] rounded-md p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="w-5 h-5 text-[#C45C62] shrink-0 mt-0.5" />
        <div>
          <h2 className="text-sm font-semibold text-[#171A22]">{title}</h2>
          <p className="text-sm text-[#626B78] mt-1">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-[#171A22] bg-[#F7F8FA] border border-[#E6E9EF] rounded-md hover:bg-[#F0F2F5] transition-colors whitespace-nowrap shrink-0"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Retry request
        </button>
      )}
    </div>
  );
}

export function EmptyBlock({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="bg-white border border-[#E6E9EF] rounded-md p-10 text-center">
      <h3 className="text-sm font-semibold text-[#171A22]">{title}</h3>
      <p className="text-sm text-[#626B78] mt-1.5 max-w-md mx-auto">{description}</p>
      {action && <div className="mt-4 flex justify-center">{action}</div>}
    </div>
  );
}
