import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { FeatureUpload } from "@/components/feature-upload";
import { Button } from "@/components/ui/button";

export default function FeaturePage() {
  return (
    <div className="flex-1 bg-background p-6 text-foreground">
      <Button asChild variant="ghost" size="sm">
        <Link href="/">
          <ArrowLeft aria-hidden="true" />
          메인으로
        </Link>
      </Button>
      <FeatureUpload />
    </div>
  );
}
