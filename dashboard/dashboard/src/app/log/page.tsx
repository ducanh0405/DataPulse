import { Suspense } from 'react';
import '../../styles/log.css';
import { LogScreen } from '../../components/log/LogScreen';

// The screen reads ?id= in the browser, so the page is built once and the query is read at run time.
export default function Page() {
  return (
    <Suspense fallback={null}>
      <LogScreen />
    </Suspense>
  );
}
