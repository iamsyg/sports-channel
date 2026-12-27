export type NewsCategory = 'All' | 'Cricket' | 'T20' | 'Tests' | 'Analysis' | 'Other Sports';

export interface SportsNewsItem {
  id: string;
  title: string;
  category: Exclude<NewsCategory, 'All'>;
  excerpt: string;
  body: string[];
  source: string;
  publishedAt: string;
  readTime: string;
  featured?: boolean;
}

export const NEWS_CATEGORIES: NewsCategory[] = [
  'All',
  'Cricket',
  'T20',
  'Tests',
  'Analysis',
  'Other Sports',
];

export const SPORTS_NEWS_ITEMS: SportsNewsItem[] = [
  {
    id: 'death-overs-yorker-plans',
    title: 'How Death-Over Bowling Plans Are Shifting Toward Wide Yorkers and Off-Pace Length',
    category: 'Analysis',
    excerpt:
      'Franchise captains are pairing wide-line yorkers with hard-length slower balls to cut boundary rates in overs 17 to 20.',
    body: [
      'Across recent short-format tournaments, teams defending totals in the final four overs have increasingly moved away from predictable straight yorkers in favour of wider lines outside off stump.',
      'By forcing batters to reach across the crease, bowling units reduce high-percentage leg-side hit zones while protecting the long boundary.',
      'Matchups still drive field placement: captains routinely hold back one pace-off specialist for hitters who rely on straight-bat lofted drives.',
    ],
    source: 'Krikbuzz Desk',
    publishedAt: '27 Dec 2026',
    readTime: '4 min read',
    featured: true,
  },
  {
    id: 't20-powerplay-tempo',
    title: 'Aggressive Powerplay Batting Keeps Average Six-Over Totals Climbing',
    category: 'T20',
    excerpt:
      'Top-order pairs continue targeting 55+ runs inside the field restrictions, putting extra pressure on new-ball spinners.',
    body: [
      'Teams entering the middle overs with two wickets in hand and more than nine runs an over are winning the vast majority of T20 contests.',
      'Coaches increasingly deploy designated powerplay accelerators to absorb risk while deeper middle orders stabilize chases.',
    ],
    source: 'Krikbuzz Desk',
    publishedAt: '27 Dec 2026',
    readTime: '3 min read',
  },
  {
    id: 'test-pitch-deterioration',
    title: 'Red-Ball Series Focus: Third-Session Reverse Swing and Day-Four Footmarks',
    category: 'Tests',
    excerpt:
      'Pacers maintaining an abrasive seam have found decisive movement after the 55-over mark on drier surfaces.',
    body: [
      'Traditional attrition remains vital in Test cricket. Sides that build dot-ball pressure in the first hour after lunch are creating late-day collapses.',
      'Captains are also rotating shorter, sharper bursts from express bowlers to preserve ball condition through the evening session.',
    ],
    source: 'Krikbuzz Desk',
    publishedAt: '26 Dec 2026',
    readTime: '5 min read',
  },
  {
    id: 'wicketkeeper-drills',
    title: 'Keeping Up to the Stumps: Why Modern Keepers Train Footwork Like Slip Fielders',
    category: 'Cricket',
    excerpt:
      'Quick lateral transfers and softer hands are turning half-chances off medium pacers into match-turning dismissals.',
    body: [
      'As batters step outside the crease to disrupt bowling lengths, standing up to seamers has become a key tactical counter.',
      'Wicketkeepers now spend dedicated sessions on delayed reaction catches and rapid stumping releases against deflected deliveries.',
    ],
    source: 'Krikbuzz Desk',
    publishedAt: '26 Dec 2026',
    readTime: '3 min read',
  },
  {
    id: 'womens-domestic-calendar',
    title: 'Expanded Domestic Schedule Opens Fresh Opportunities for Emerging All-Rounders',
    category: 'Cricket',
    excerpt:
      'More competitive fixtures across white-ball formats are giving young batters and seamers valuable crunch-time minutes.',
    body: [
      'Selectors emphasize multi-format adaptability as domestic academies integrate match-simulation drills with workload tracking.',
      'Consistent performances in high-pressure chases are increasingly serving as the fastest bridge into international squads.',
    ],
    source: 'Krikbuzz Desk',
    publishedAt: '25 Dec 2026',
    readTime: '3 min read',
  },
  {
    id: 'multi-sport-recovery-science',
    title: 'Beyond Cricket: How Football and Athletics Use Micro-Load Recovery Between Fixtures',
    category: 'Other Sports',
    excerpt:
      'Short recovery windows in tight calendars are pushing sports science teams toward sleep tracking and low-impact mobility blocks.',
    body: [
      'Clubs competing across league and continental schedules prioritize acute-to-chronic workload ratios to keep explosive athletes sharp.',
      'Simple protocols—hydration planning, targeted eccentric strength work, and controlled travel recovery—continue to deliver the biggest gains.',
    ],
    source: 'Sports Science Brief',
    publishedAt: '25 Dec 2026',
    readTime: '4 min read',
  },
  {
    id: 'badminton-rally-tempo',
    title: 'High-Speed Net Play Dominates Year-End Badminton Finals',
    category: 'Other Sports',
    excerpt:
      'Tighter net tumbles and flatter mid-court drives forced players into faster defensive resets during decisive third games.',
    body: [
      'Championship contenders leaned heavily on first-three-shot dominance to prevent opponents from settling into long baseline rallies.',
      'Precision serving variation emerged as the difference-maker during late deuce exchanges.',
    ],
    source: 'Other Sports Wire',
    publishedAt: '24 Dec 2026',
    readTime: '2 min read',
  },
];
