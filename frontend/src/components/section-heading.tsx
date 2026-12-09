export function SectionHeading({ number, title }: { number: string; title: string }) {
  return (
    <div className="flex items-center gap-3">
      <span className="font-dot text-2xl leading-none font-black text-primary">{number}</span>
      <h2 className="font-heading text-base font-medium">{title}</h2>
      <span aria-hidden className="flex-1 border-t border-dotted border-rule" />
    </div>
  );
}