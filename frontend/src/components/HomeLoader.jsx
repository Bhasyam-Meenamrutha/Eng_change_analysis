import TypingIndicator from "./TypingIndicator";

export default function HomeLoader({ message = "Loading workspace..." }) {
  return (
    <div className="homeloader" role="status" aria-live="polite">
      <div className="text-lg font-bold tracking-tight text-primary montserrat-font">
        Engineering Change Impact Analyzer
      </div>
      <TypingIndicator />
      <span className="text-sm text-muted">{message}</span>
    </div>
  );
}
