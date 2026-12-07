import { ArrowLeft } from "lucide-react";
import { LoginForm } from "@/components/login-form";
import { Button } from "@/components/ui/button";

type LoginPageProps = {
  onLogin: (email: string, isAdmin?: boolean) => void;
  onBack?: () => void;
};

export function LoginPage({ onLogin, onBack }: LoginPageProps) {
  return (
    <div className="flex min-h-svh flex-col items-center justify-center bg-muted p-6 md:p-10">
      <div className="w-full max-w-sm md:max-w-4xl">
        {onBack && (
          <div className="mb-4">
            <Button type="button" variant="ghost" size="sm" onClick={onBack}>
              <ArrowLeft />
              메인으로
            </Button>
          </div>
        )}
        <LoginForm onLogin={onLogin} />
      </div>
    </div>
  );
}
