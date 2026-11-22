import { Suspense } from 'react';
import '../../styles/ask.css';
import { AskScreen } from '../../components/ask/AskScreen';

export default function Page() {
  return (
    <Suspense>
      <AskScreen />
    </Suspense>
  );
}
