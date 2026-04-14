import { FileText } from "lucide-react";
import { getFileUrl } from "@/lib/api";

interface DocumentCardProps {
  title: string;
  fileUrl?: string;
  filePath?: string;
  id?: number;
  extra?: React.ReactNode;
  className?: string;
}

export function DocumentCard({ title, fileUrl, filePath, extra, className }: DocumentCardProps) {
  const url = fileUrl || (filePath ? getFileUrl(filePath) : "#");
  const lowerUrl = url.toLowerCase();
  const isPdf = lowerUrl.includes(".pdf");
  const isImage = [".png", ".jpg", ".jpeg", ".webp", ".gif"].some((ext) => lowerUrl.includes(ext));
  const previewUrl = isPdf ? `${url}#page=1&view=fitH` : url;

  return (
    <div
      className={`group flex items-center gap-3 rounded-md border bg-card p-3 cursor-pointer hover:border-primary/40 hover:shadow-sm transition-all ${className || ""}`}
      onClick={() => url !== "#" && window.open(url, "_blank")}
    >
      <div className="w-16 h-20 rounded bg-muted/70 border border-border flex items-center justify-center shrink-0 overflow-hidden">
        {isImage && (
          <img
            src={previewUrl}
            alt="Document preview"
            className="h-full w-full object-cover pointer-events-none"
            loading="lazy"
          />
        )}
        {isPdf && (
          <iframe
            src={previewUrl}
            title="Document preview"
            className="h-full w-full pointer-events-none"
          />
        )}
        {!isImage && !isPdf && <FileText className="h-4 w-4 text-muted-foreground" />}
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium truncate">{title}</p>
        {extra}
      </div>
    </div>
  );
}
