import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";

type OtpCodeFieldProps = {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
};

/** Google OTP 앱의 6자리 번호 입력. 숫자만 받습니다. */
export function OtpCodeField({ id, label, value, onChange }: OtpCodeFieldProps) {
  return (
    <Field>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <Input
        id={id}
        inputMode="numeric"
        autoComplete="one-time-code"
        pattern="[0-9]{6}"
        title="6자리 숫자"
        placeholder="000000"
        value={value}
        onChange={(event) => onChange(event.target.value.replace(/[^0-9]/g, "").slice(0, 6))}
        className="h-11 text-center font-mono text-xl tracking-[0.4em] md:text-xl"
        required
      />
    </Field>
  );
}
