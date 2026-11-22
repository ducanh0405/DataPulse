import type { ReportDict } from './report.en';

export const reportVi: ReportDict = {
  weekLabel: 'Tuần',
  weekOption: 'Tuần {n}/{year}',
  printButton: 'Tải về dạng in / lưu PDF',
  noBaseline: 'Chưa có mức nền',
  alertsThisWeek: 'Cảnh báo trong tuần',
  noAlertsThisWeek: 'Không có cảnh báo trong tuần này.',
  baselinesAgree: '{agree}/{total} mức nền đồng thuận',
  causeLabel: 'Nguyên nhân',
  actionLabel: 'Hành động đề xuất',
  actionRecipient: 'Gửi: {recipient}',
  actionNone: 'Chưa có hành động đề xuất',
  viewExplanation: 'Xem giải thích',
  weeklyLegend: 'Đường liền: thực tế. Đường đứt: mức nền.',
  reportLoadFailed: 'Không tải được báo cáo.',
  reportEmpty: 'Không có số liệu cho vùng và tuần này.',
  reportNoRegion: 'Chưa có vùng nào để lập báo cáo.',
  regionSampleOnly: 'Báo cáo mẫu chỉ có Hà Nội.',
};
