export function BackgroundFrame() {
  return (
    <>
      {/* column guides, behind the content */}
      <div aria-hidden className="pointer-events-none fixed inset-0 -z-10">
        <div className="absolute inset-y-0 left-[8%] hidden border-l border-dotted border-rule lg:block" />
        <div className="absolute inset-y-0 right-[8%] hidden border-l border-dotted border-rule lg:block" />
      </div>

      {/* frame, above the content: solid strips hide anything that scrolls
          outside the dotted line, then the dotted line is drawn on top */}
      <div aria-hidden className="pointer-events-none fixed inset-0 z-40">
        <div className="absolute inset-x-0 top-0 h-[13px] bg-background md:h-[21px]" />
        <div className="absolute inset-x-0 bottom-0 h-[13px] bg-background md:h-[21px]" />
        <div className="absolute inset-y-0 left-0 w-[13px] bg-background md:w-[21px]" />
        <div className="absolute inset-y-0 right-0 w-[13px] bg-background md:w-[21px]" />
        <div className="absolute inset-3 border border-dotted border-rule md:inset-5" />
      </div>
    </>
  );
}