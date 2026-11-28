import { Award, Crown, Medal } from 'lucide-react';
import { StudentAvatar } from '../common/StudentAvatar';

export function LeaderboardPodium({ topThree }) {
  if (!topThree || topThree.length < 3) return null;

  const [first, second, third] = topThree;
  const podiumOrder = [
    {
      entry: second,
      place: 2,
      cardClass: 'border-[#D4D6EA] bg-gradient-to-b from-white to-[#F0F1FA]',
      icon: Medal,
      iconColor: 'text-[#6E7391]',
      heightClass: 'md:mt-6',
    },
    {
      entry: first,
      place: 1,
      cardClass: 'border-[#FDE29B] bg-gradient-to-b from-[#FFFDF5] to-[#FFF5D9]',
      icon: Crown,
      iconColor: 'text-[#D99B00]',
      heightClass: '',
    },
    {
      entry: third,
      place: 3,
      cardClass: 'border-[#F7D1BA] bg-gradient-to-b from-white to-[#FFF2EA]',
      icon: Award,
      iconColor: 'text-[#C26D3B]',
      heightClass: 'md:mt-8',
    },
  ];

  return (
    <section className="grid grid-cols-1 gap-4 md:grid-cols-3 md:items-end">
      {podiumOrder.map((slot) => {
        const Icon = slot.icon;
        const { entry } = slot;
        return (
          <div
            key={entry.id}
            className={`relative rounded-3xl border p-5 text-center shadow-sm transition hover:-translate-y-1 ${slot.cardClass} ${slot.heightClass}`}
          >
            <div className="mx-auto mb-3 flex w-fit items-center gap-1.5 rounded-full bg-white px-3 py-1 text-xs font-extrabold shadow-xs">
              <Icon className={`h-4 w-4 ${slot.iconColor}`} />
              <span>#{slot.place} Place</span>
            </div>

            <div className="flex justify-center">
              <StudentAvatar
                name={entry.name}
                color={entry.avatarColor}
                size={slot.place === 1 ? 'xl' : 'lg'}
                highlight={entry.isCurrentUser}
              />
            </div>

            <h3 className="mt-3 truncate text-base font-extrabold text-[#252640]">
              {entry.name} {entry.isCurrentUser && '(You)'}
            </h3>
            <p className="text-xs font-semibold text-[#777B98]">
              {entry.regNo} • {entry.department}
            </p>

            <div className="mt-4 flex items-center justify-center gap-3 rounded-2xl bg-white/85 px-3 py-2.5 text-xs">
              <div>
                <p className="font-extrabold text-[#5741C8] tabular-nums">{entry.points}</p>
                <p className="text-[10px] font-semibold text-[#777B98]">Points</p>
              </div>
              <span className="h-6 w-px bg-[#E9E9F2]" />
              <div>
                <p className="font-extrabold text-[#1E8E68] tabular-nums">{entry.solvedCount}</p>
                <p className="text-[10px] font-semibold text-[#777B98]">Solved</p>
              </div>
              <span className="h-6 w-px bg-[#E9E9F2]" />
              <div>
                <p className="font-extrabold text-[#D97706] tabular-nums">{entry.currentStreak}d</p>
                <p className="text-[10px] font-semibold text-[#777B98]">Streak</p>
              </div>
            </div>
          </div>
        );
      })}
    </section>
  );
}
