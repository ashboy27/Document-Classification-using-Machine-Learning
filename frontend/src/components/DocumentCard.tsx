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

  return (
    <div
      className={`group flex items-center gap-3 rounded-md border bg-card p-3 cursor-pointer hover:border-primary/40 hover:shadow-sm transition-all ${className || ""}`}
      onClick={() => window.open(url, "_blank")}
    >
      <div className="w-9 h-9 rounded bg-muted flex items-center justify-center shrink-0">
        <FileText className="h-4 w-4 text-muted-foreground" />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium truncate">{title}</p>
        {extra}
      </div>
    </div>
  );
}
