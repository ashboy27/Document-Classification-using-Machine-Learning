import { FileText } from "lucide-react";
import { getFileUrl } from "@/lib/api";

interface DocumentCardProps {
  title: string;
  fileUrl?: string;
  filePath?: string;
  id?: number;
  extra?: React.ReactNode;
  leading?: React.ReactNode;
  className?: string;
  showPreview?: boolean;
  openOnClick?: boolean;
}

export function DocumentCard({
  title,
  fileUrl,
  filePath,
  extra,
  leading,
  className,
  showPreview = true,
  openOnClick = true,
}: DocumentCardProps) {
  const url = fileUrl || (filePath ? getFileUrl(filePath) : "#");
  const lowerUrl = url.toLowerCase();
  const isImage = [".png", ".jpg", ".jpeg", ".webp", ".gif"].some((ext) => lowerUrl.includes(ext));

  return (
    <div
      className={`group flex items-center gap-3 rounded-md border bg-card p-3 cursor-pointer hover:border-primary/40 hover:shadow-sm transition-all ${className || ""}`}
      onClick={() => openOnClick && url !== "#" && window.open(url, "_blank")}
    >
      {leading && (
        <div className="shrink-0" onClick={(e) => e.stopPropagation()}>
          {leading}
        </div>
      )}
      <div className="w-16 h-20 rounded bg-muted/70 border border-border flex items-center justify-center shrink-0 overflow-hidden">
        {showPreview && isImage ? (
          <img
            src={url}
            alt="Document preview"
            className="h-full w-full object-cover pointer-events-none"
            loading="lazy"
          />
        ) : (
          <FileText className="h-4 w-4 text-muted-foreground" />
        )}
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium truncate">{title}</p>
        {extra}
      </div>
    </div>
  );
}
