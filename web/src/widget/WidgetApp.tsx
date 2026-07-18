import { ChatProvider } from '@/context';
import { WidgetAuthProvider } from './WidgetAuthContext';
import { WidgetShell } from './WidgetShell';

interface WidgetAppProps {
  enterpriseId: string;
}

export function WidgetApp({ enterpriseId }: WidgetAppProps) {
  return (
    <WidgetAuthProvider enterpriseId={enterpriseId}>
      <ChatProvider>
        <WidgetShell enterpriseId={enterpriseId} />
      </ChatProvider>
    </WidgetAuthProvider>
  );
}
