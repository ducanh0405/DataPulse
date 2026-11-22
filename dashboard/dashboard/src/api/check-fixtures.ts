// Compile-only self-check: every mock fixture must fit its type (run with tsc --noEmit, see public/mock/README.md).
// A JSON import has `string` where the type has a literal union, so Widen turns every string
// into `string`. Required fields, nulls and nesting are checked; enum values are not.
import type {
  AlertDetail, Answer, Brief, LogList, Report, Status, TranscribeResponse,
} from './types';

import status from '../../public/mock/api/v1/status.json';
import briefEn from '../../public/mock/api/v1/brief.en.json';
import briefVi from '../../public/mock/api/v1/brief.vi.json';
import briefQuiet from '../../public/mock/api/v1/brief.quiet.json';
import briefDataError from '../../public/mock/api/v1/brief.data_error.json';
import alert0001 from '../../public/mock/api/v1/alerts/W-20261116-0001.json';
import alert0002 from '../../public/mock/api/v1/alerts/W-20261116-0002.json';
import alert0003 from '../../public/mock/api/v1/alerts/W-20261116-0003.json';
import answered from '../../public/mock/api/v1/answers/answered.json';
import refused from '../../public/mock/api/v1/answers/refused.json';
import insufficientEvidence from '../../public/mock/api/v1/answers/insufficient_evidence.json';
import clarify from '../../public/mock/api/v1/answers/clarify.json';
import transcribe from '../../public/mock/api/v1/speech/transcribe.json';
import report from '../../public/mock/api/v1/report.json';
import logs from '../../public/mock/api/v1/logs.json';

type Widen<T> = T extends string
  ? string
  : T extends readonly (infer U)[]
    ? Widen<U>[]
    : T extends object
      ? { [K in keyof T]: Widen<T[K]> }
      : T;

export const checks: unknown[] = [
  status satisfies Widen<Status>,
  briefEn satisfies Widen<Brief>,
  briefVi satisfies Widen<Brief>,
  briefQuiet satisfies Widen<Brief>,
  briefDataError satisfies Widen<Brief>,
  alert0001 satisfies Widen<AlertDetail>,
  alert0002 satisfies Widen<AlertDetail>,
  alert0003 satisfies Widen<AlertDetail>,
  answered satisfies Widen<Answer>,
  refused satisfies Widen<Answer>,
  insufficientEvidence satisfies Widen<Answer>,
  clarify satisfies Widen<Answer>,
  transcribe satisfies Widen<TranscribeResponse>,
  report satisfies Widen<Report>,
  logs satisfies Widen<LogList>,
];
