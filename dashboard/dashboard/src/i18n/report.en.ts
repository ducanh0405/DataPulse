// Labels of the report screen only. Shared labels are in common.en.ts. The title, tiles, alerts and chart titles come from the API and are shown as sent.
export const reportEn = {
  weekLabel: 'Week',
  weekOption: 'Week {n}/{year}',
  printButton: 'Download as print / save to PDF',
  noBaseline: 'No baseline',
  alertsThisWeek: 'Alerts this week',
  noAlertsThisWeek: 'No alerts this week.',
  baselinesAgree: '{agree}/{total} baselines agree',
  causeLabel: 'Cause',
  actionLabel: 'Recommended action',
  actionRecipient: 'For: {recipient}',
  actionNone: 'No action recommended',
  viewExplanation: 'View explanation',
  weeklyLegend: 'Solid line: actual. Dashed line: baseline.',
  reportLoadFailed: 'Could not load the report.',
  reportEmpty: 'There are no figures for this region and week.',
  reportNoRegion: 'No region to report on yet.',
  regionSampleOnly: 'The sample report covers Hanoi only.',
};

export type ReportDict = Record<keyof typeof reportEn, string>;
