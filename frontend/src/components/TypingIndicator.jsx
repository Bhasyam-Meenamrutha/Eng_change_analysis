export default function TypingIndicator({ className = "" }) {
  return (
    <div className={`typing-indicator ${className}`} aria-label="Loading">
      <span />
      <span />
      <span />
    </div>
  );
}
