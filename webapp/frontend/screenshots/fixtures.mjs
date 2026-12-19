// Public example identities only. Nothing here authenticates with a real service.
export const now = '2026-11-27T12:00:00Z'
export const users = [
  { id: 1, name: 'User Example', email: 'user@example.com' },
  { id: 2, name: 'Alex Example', email: 'alex@example.com' },
]
export const me = {
  ...users[0],
  isAdmin: true,
  ncoreUser: 'example-user',
  isNcoreCredentialSet: true,
}
export const devices = ['Living Room', 'Home Server', 'Laptop'].map(
  (name, index) => ({
    id: index + 1,
    name,
    token: `example-device-token-${index + 1}`,
    active: index < 2,
    settings: {
      movies_path: '/movies',
      series_path: '/series',
      musics_path: '/music',
      books_path: '/books',
      programs_path: '/programs',
      games_path: '/games',
      default_path: '/downloads',
    },
    userEmails: ['user@example.com', 'alex@example.com'],
  })
)
export const torrents = Array.from({ length: 10 }, (_, i) => ({
  id: i + 1,
  name: `Dummy.download.${i + 1}`,
  progress: [100, 72, 38, 0][i % 4],
  status: ['seeding', 'downloading', 'stopped', 'queued'][i % 4],
  detailsUrl: `https://example.com/torrents/${i + 1}`,
}))
export const searchResults = [
  'Harry.Potter.es.az.azkabani.fogoly.2004.BDRip.x264.Hun.eStone',
  'Harry.Potter.es.a.bolcsek.kove.2001.BDRip.x264.Hun.eStone',
  'Harry.Potter.es.a.tuz.serlege.2005.BDRip.x264.Hun.eStone',
  'Harry.Potter.es.a.Halal.ereklyei.II.resz.2011.BDRip.x264.Hun.eStone',
  'Harry.Potter.es.a.Halal.ereklyei.I.resz.2010.BDRip.x264.Hun.eStone',
  'Harry.Potter.es.a.titkok.kamraja.2002.BDRip.x264.Hun.eStone',
].map((title, i) => ({
  id: i + 1,
  title,
  category: 'xvid_hun',
  size: [
    '2.19 GiB',
    '2.34 GiB',
    '2.26 GiB',
    '1.95 GiB',
    '2.20 GiB',
    '2.50 GiB',
  ][i],
  seeders: [978, 845, 792, 790, 787, 766][i],
  leechers: [73, 65, 57, 55, 66, 48][i],
  url: `https://example.com/torrents/${i + 1}`,
  available: [1, 2],
}))
export const movies = [
  {
    tmdbId: 11,
    imdbId: 'tt0076759',
    title: 'Star Wars',
    year: 1977,
    rating: 8.2,
    mediaType: 'movie',
    poster: '/guide-assets/star-wars.png',
    overview:
      'Luke Skywalker joins Princess Leia and Han Solo on a mission to rescue the princess and restore freedom to the galaxy.',
  },
  {
    tmdbId: 4194,
    imdbId: 'tt0458290',
    title: 'Star Wars: The Clone Wars',
    year: 2008,
    rating: 8.5,
    mediaType: 'tv',
    poster: '/guide-assets/clone-wars.png',
    overview:
      'Jedi Knights lead the Grand Army of the Republic against the droid army of the Separatists.',
  },
]
export const sessions = [
  {
    jti: 'example-web-session',
    userId: 1,
    userName: users[0].name,
    userEmail: users[0].email,
    clientType: 'web',
    createdAt: '2026-11-26T09:00:00Z',
    lastUsedAt: '2026-11-27T11:55:00Z',
  },
  {
    jti: 'example-cli-session',
    userId: 1,
    userName: users[0].name,
    userEmail: users[0].email,
    clientType: 'cli',
    createdAt: '2026-11-25T15:30:00Z',
    lastUsedAt: '2026-11-27T10:00:00Z',
  },
  {
    jti: 'example-alex-session',
    userId: 2,
    userName: users[1].name,
    userEmail: users[1].email,
    clientType: 'web',
    createdAt: '2026-11-27T08:00:00Z',
    lastUsedAt: '2026-11-27T11:00:00Z',
  },
]
export const wishlist = [
  {
    id: 1,
    imdbId: 'tt0076759',
    title: 'Star Wars',
    deviceId: 1,
    deviceName: 'Living Room',
    torrentType: 'hd_hun',
    createdAt: '2026-11-26T09:00:00Z',
  },
  {
    id: 2,
    imdbId: 'tt0080684',
    title: 'The Empire Strikes Back',
    deviceId: 2,
    deviceName: 'Home Server',
    torrentType: 'hd',
    createdAt: '2026-11-25T15:30:00Z',
  },
]

export const mcpTokens = [
  {
    id: 1,
    name: 'Desktop assistant',
    prefix: 'cdm_mcp_example1',
    createdAt: '2026-11-26T09:00:00Z',
    lastUsedAt: '2026-11-27T11:55:00Z',
  },
  {
    id: 2,
    name: 'Home assistant',
    prefix: 'cdm_mcp_example2',
    createdAt: '2026-11-25T10:00:00Z',
    lastUsedAt: null,
  },
]
