import { calculatePeerTotalPoints } from '../utils/scoring';

export const DEMO_STUDENT = {
  id: 'stu-raviram',
  name: 'Raviram Anbumani',
  regNo: '23BITXXX',
  email: 'raviram.23bit@svce.ac.in',
  college: 'SVCE',
  department: 'Information Technology. (B.Tech.)',
  year: 'Third Year',
  leetcodeUsername: 'raviram',
  avatarColor: '#7357E8',
  isCurrentUser: true,
};

/**
 * Underlying component stats for top peers — points are ALWAYS computed
 * via `calculatePeerTotalPoints` (never arbitrarily assigned!).
 * Includes intentional equal-point tie cases so tie-breaker rules visibly operate.
 */
const TOP_SEVEN_PEER_SPECS = [
  {
    name: 'Aarav Subramanian',
    regNo: '22BCS014',
    dept: 'Computer Science and Engineering. (B.E.)',
    year: 'Final Year',
    easySolved: 2,
    mediumSolved: 5,
    hardSolved: 4,
    loginDaysCount: 12,
    timeBonusPoints: 218,
    longestStreak: 11,
    currentStreak: 11,
    earliestAcceptedTimeMs: new Date('2026-12-01T00:42:00+05:30').getTime(),
    movement: 0,
  },
  {
    name: 'Meenakshi Sundaram',
    regNo: '23BIT042',
    dept: 'Information Technology',
    year: 'Third Year',
    easySolved: 2,
    mediumSolved: 5,
    hardSolved: 4,
    loginDaysCount: 12,
    timeBonusPoints: 204,
    longestStreak: 11,
    currentStreak: 11,
    earliestAcceptedTimeMs: new Date('2026-12-01T01:15:00+05:30').getTime(),
    movement: 1,
  },
  {
    name: 'Karthik Narayanan',
    regNo: '22BCS089',
    dept: 'Computer Science and Engineering. (B.E.)',
    year: 'Final Year',
    easySolved: 2,
    mediumSolved: 5,
    hardSolved: 4,
    loginDaysCount: 11,
    timeBonusPoints: 196,
    longestStreak: 9,
    currentStreak: 9,
    earliestAcceptedTimeMs: new Date('2026-12-01T02:20:00+05:30').getTime(),
    movement: -1,
  },
  {
    name: 'Diya Balasubramanian',
    regNo: '23BAD019',
    dept: 'Artificial Intelligence and Data Science. (B.Tech.)',
    year: 'Third Year',
    easySolved: 2,
    mediumSolved: 6,
    hardSolved: 3,
    loginDaysCount: 12,
    timeBonusPoints: 192,
    longestStreak: 11,
    currentStreak: 11,
    earliestAcceptedTimeMs: new Date('2026-12-01T03:05:00+05:30').getTime(),
    movement: 2,
  },
  {
    name: 'Pranav Krishnan',
    regNo: '22BIT031',
    dept: 'Information Technology',
    year: 'Final Year',
    easySolved: 1,
    mediumSolved: 5,
    hardSolved: 4,
    loginDaysCount: 12,
    timeBonusPoints: 184,
    longestStreak: 10,
    currentStreak: 10,
    earliestAcceptedTimeMs: new Date('2026-12-01T04:12:00+05:30').getTime(),
    movement: 0,
  },
  {
    name: 'Harini Venkataraman',
    regNo: '23BCS112',
    dept: 'Computer Science and Engineering. (B.E.)',
    year: 'Third Year',
    easySolved: 2,
    mediumSolved: 4,
    hardSolved: 4,
    loginDaysCount: 11,
    timeBonusPoints: 180,
    longestStreak: 9,
    currentStreak: 9,
    earliestAcceptedTimeMs: new Date('2026-12-01T05:10:00+05:30').getTime(),
    movement: 1,
  },
  {
    name: 'Siddharth Rajagopal',
    regNo: '23BEC055',
    dept: 'Electronics and Communication Engineering. (B.E.)',
    year: 'Third Year',
    easySolved: 1,
    mediumSolved: 5,
    hardSolved: 4,
    loginDaysCount: 11,
    timeBonusPoints: 168,
    longestStreak: 8,
    currentStreak: 8,
    earliestAcceptedTimeMs: new Date('2026-12-01T06:00:00+05:30').getTime(),
    movement: -2,
  },
];

const FIRST_NAMES = [
  'Nandini', 'Vikram', 'Ananya', 'Rohan', 'Keerthana', 'Aditya', 'Shruti', 'Arjun', 'Divya', 'Kishore',
  'Sneha', 'Tarun', 'Vaishnavi', 'Gokul', 'Kavya', 'Nikhil', 'Pooja', 'Ashwin', 'Lakshmi', 'Sanjay',
  'Bhavana', 'Manoj', 'Swathi', 'Deepak', 'Aishwarya', 'Harish', 'Nithya', 'Varun', 'Priya', 'Akash',
  'Rithika', 'Surya', 'Janani', 'Dinesh', 'Pavithra', 'Naveen', 'Madhumitha', 'Vignesh', 'Aparna', 'Abhishek',
  'Ramya', 'Kavin', 'Shalini', 'Bala', 'Samyuktha', 'Yashwanth', 'Neha', 'Pradeep', 'Soundarya', 'Kiran',
  'Monika', 'Sathish', 'Lavanya', 'Adithya', 'Sindhu', 'Gautham', 'Varsha', 'Praveen', 'Mythili', 'Ragul',
  'Subiksha', 'Sriram', 'Tejaswini', 'Mithun', 'Deepika', 'Tharun', 'Archana', 'Balaji', 'Abinaya', 'Santhosh',
  'Kaviya', 'Vishal', 'Dhanya', 'Nitin', 'Mahalakshmi', 'Aravind', 'Keerthi', 'Suresh', 'Sharmila', 'Eswar',
  'Gayathri', 'Logesh', 'Tamizh', 'Yogesh', 'Preethi', 'Murali', 'Roshini', 'Chetan', 'Anusha', 'Surya',
  'Vasanth', 'Kanimozhi',
];

const LAST_NAMES = [
  'Raghavan', 'Chandran', 'Natrajan', 'Iyer', 'Srinivasan', 'Moorthy', 'Murugan', 'Ramesh', 'Ganesh', 'Krishnamoorthy',
  'Selvam', 'Baskaran', 'Perumal', 'Sankar', 'Venkatesh', 'Anandan', 'Palanisamy', 'Kumar', 'Prakash', 'Sekar',
  'Sundar', 'Nagarajan', 'Subramani', 'Karthikeyan', 'Thangavel', 'Balasubramani', 'Rajendran', 'Elango', 'Manickam', 'Govindan',
];

const DEPARTMENTS = [
  { code: 'BCS', name: 'Computer Science and Engineering. (B.E.)' },
  { code: 'BIT', name: 'Information Technology. (B.Tech.)' },
  { code: 'BAD', name: 'Artificial Intelligence and Data Science. (B.Tech.)' },
  { code: 'BEC', name: 'Electronics and Communication Engineering. (B.E.)' },
  { code: 'BEE', name: 'Electrical and Electronics Engineering. (B.E.)' },
];

const YEARS = ['Second Year', 'Third Year', 'Final Year', 'First Year'];
const AVATAR_PALETTE = ['#7357E8', '#54A9F5', '#45CDA0', '#5741C8', '#F59E0B', '#EC4899', '#6366F1'];

function buildMockPeers() {
  const peers = TOP_SEVEN_PEER_SPECS.map((p, idx) => {
    const solvedCount = p.easySolved + p.mediumSolved + p.hardSolved;
    const points = calculatePeerTotalPoints(p);
    return {
      id: `stu-peer-${idx + 1}`,
      name: p.name,
      regNo: p.regNo,
      college: 'SVCE',
      department: p.dept,
      year: p.year,
      leetcodeUsername: p.name.toLowerCase().replace(/[^a-z]/g, '').slice(0, 12),
      avatarColor: AVATAR_PALETTE[idx % AVATAR_PALETTE.length],
      solvedCount,
      easySolved: p.easySolved,
      mediumSolved: p.mediumSolved,
      hardSolved: p.hardSolved,
      loginDaysCount: p.loginDaysCount,
      timeBonusPoints: p.timeBonusPoints,
      longestStreak: p.longestStreak,
      currentStreak: p.currentStreak,
      earliestAcceptedTimeMs: p.earliestAcceptedTimeMs,
      points,
      rankMovement: p.movement,
      isCurrentUser: false,
    };
  });

  // 92 additional deterministic participants (7 + Raviram + 92 = 100 total)
  for (let i = 0; i < 92; i += 1) {
    const firstName = FIRST_NAMES[i % FIRST_NAMES.length];
    const lastName = LAST_NAMES[(i * 7 + 3) % LAST_NAMES.length];
    const dept = DEPARTMENTS[(i * 3) % DEPARTMENTS.length];
    const batchPrefix = ['22', '23', '24', '25'][i % 4];
    const roll = String(((i * 13) % 180) + 1).padStart(3, '0');
    const regNo = `${batchPrefix}${dept.code}${roll}`;

    const solvedCount = Math.max(1, 10 - Math.floor(i / 10));
    const hardSolved = Math.max(0, Math.min(3, Math.floor((solvedCount - 1) / 3)));
    const mediumSolved = Math.max(0, Math.floor((solvedCount - hardSolved) * 0.6));
    const easySolved = Math.max(0, solvedCount - hardSolved - mediumSolved);
    const loginDaysCount = Math.min(12, Math.max(solvedCount, 12 - (i % 4)));
    const longestStreak = Math.max(1, Math.min(solvedCount, 8 - Math.floor(i / 14)));
    const currentStreak = i % 5 === 0 ? 0 : Math.min(longestStreak, Math.max(0, longestStreak - (i % 3)));
    const timeBonusPoints = Math.max(12, solvedCount * Math.max(13, 21 - Math.floor(i / 10)));
    const earliestAcceptedTimeMs =
      new Date('2026-12-01T04:00:00+05:30').getTime() + i * 180000;

    const points = calculatePeerTotalPoints({
      easySolved,
      mediumSolved,
      hardSolved,
      loginDaysCount,
      timeBonusPoints,
      longestStreak,
    });

    const movements = [2, 1, 0, -1, 3, -2, 0, 1, -1, 0];
    const rankMovement = movements[(i * 5) % movements.length];

    peers.push({
      id: `stu-peer-${i + 8}`,
      name: `${firstName} ${lastName}`,
      regNo,
      college: 'SVCE',
      department: dept.name,
      year: YEARS[i % YEARS.length],
      leetcodeUsername: `${firstName.toLowerCase()}_${roll}`,
      avatarColor: AVATAR_PALETTE[(i + 2) % AVATAR_PALETTE.length],
      solvedCount,
      easySolved,
      mediumSolved,
      hardSolved,
      loginDaysCount,
      timeBonusPoints,
      longestStreak,
      currentStreak,
      earliestAcceptedTimeMs,
      points,
      rankMovement,
      isCurrentUser: false,
    });
  }

  return peers;
}

export const MOCK_LEADERBOARD_PEERS = buildMockPeers();
