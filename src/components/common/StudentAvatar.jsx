function getInitials(name = '') {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return 'DD';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function StudentAvatar({ name, color = '#7357E8', size = 'md', highlight = false }) {
  const sizes = {
    sm: 'h-8 w-8 text-xs',
    md: 'h-10 w-10 text-sm',
    lg: 'h-14 w-14 text-lg',
    xl: 'h-20 w-20 text-2xl',
  };

  return (
    <div
      style={{ backgroundColor: color }}
      className={`${sizes[size] || sizes.md} ${
        highlight ? 'ring-2 ring-[#7357E8] ring-offset-2 ring-offset-white' : ''
      } flex shrink-0 items-center justify-center rounded-full font-bold text-white shadow-sm select-none`}
      aria-label={name}
    >
      {getInitials(name)}
    </div>
  );
}
