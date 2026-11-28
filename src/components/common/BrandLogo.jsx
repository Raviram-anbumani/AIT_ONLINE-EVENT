import { Sparkles } from 'lucide-react';

export function BrandLogo({ compact = false, showTagline = false, size = 'md' }) {
  const iconBox =
    size === 'lg'
      ? 'h-12 w-12 rounded-2xl'
      : size === 'sm'
      ? 'h-8 w-8 rounded-xl'
      : 'h-10 w-10 rounded-xl';

  const textSize =
    size === 'lg' ? 'text-2xl' : size === 'sm' ? 'text-lg' : 'text-xl';

  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <div
        className={`${iconBox} relative flex shrink-0 items-center justify-center bg-gradient-to-br from-[#7357E8] to-[#5741C8] text-white shadow-md shadow-[#7357E8]/25`}
      >
        <span className="font-extrabold tracking-tight leading-none text-[1.25em]">&amp;</span>
        <span className="absolute -top-1 -right-1 flex h-4 w-4 items-center justify-center rounded-full bg-[#FFD166] text-[#5741C8] shadow-sm">
          <Sparkles className="h-2.5 w-2.5 stroke-[2.5]" />
        </span>
      </div>

      {!compact && (
        <div className="flex flex-col leading-tight">
          <span className={`${textSize} font-extrabold tracking-tight text-[#252640]`}>
            Dec
            <span className="mx-0.5 inline-block bg-gradient-to-tr from-[#7357E8] via-[#54A9F5] to-[#45CDA0] bg-clip-text text-transparent font-black">
              &amp;
            </span>
            Dash
          </span>
          {showTagline && (
            <span className="text-[11px] font-medium text-[#777B98]">
              30 Days. 30 Problems. Endless Progress.
            </span>
          )}
        </div>
      )}
    </div>
  );
}
