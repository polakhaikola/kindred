import { useCallback, useEffect, useRef, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { api, errorMessage } from '@/api';
import { Button } from '@/components/Button';
import { Card } from '@/components/Card';
import { configResult } from '@/config';
import { colors, font, leading, radius, space } from '@/theme';

// Staging runs on Render's free plan and sleeps when idle: waking it takes up to a minute.
const HEALTH_TIMEOUT_MS = 70_000;

type State =
  { phase: 'checking' } | { phase: 'ok'; ms: number } | { phase: 'error'; message: string };

function host(url: string): string {
  return url.replace(/^https?:\/\//, '');
}

/** Calls GET /health on this build's backend and shows the answer (tracker day 11). */
export function ServerStatus() {
  const [state, setState] = useState<State>({ phase: 'checking' });
  const running = useRef<AbortController | null>(null);

  // Starts a check; state changes only when the answer arrives.
  const start = useCallback(() => {
    running.current?.abort();
    const controller = new AbortController();
    running.current = controller;
    if (!api) return;
    const started = Date.now();
    api
      .get('/health', { timeoutMs: HEALTH_TIMEOUT_MS, signal: controller.signal })
      .then((health) => {
        if (controller.signal.aborted) return;
        setState(
          health.status === 'ok'
            ? { phase: 'ok', ms: Date.now() - started }
            : { phase: 'error', message: 'The server answered, but is not healthy.' },
        );
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setState({ phase: 'error', message: errorMessage(error) });
      });
  }, []);

  useEffect(() => {
    start(); // the first state is already "checking"
    return () => running.current?.abort();
  }, [start]);

  const check = () => {
    setState({ phase: 'checking' });
    start();
  };

  if (!configResult.ok) {
    return (
      <Card style={styles.card}>
        <Text style={styles.kicker}>Server</Text>
        <Text style={styles.bad}>This build has no usable API settings.</Text>
        <Text style={styles.muted}>{configResult.error}</Text>
      </Card>
    );
  }

  const { appEnv, apiUrl } = configResult.config;
  return (
    <Card style={styles.card}>
      <Text style={styles.kicker}>Server</Text>
      <View style={styles.row} accessible accessibilityLiveRegion="polite">
        <View
          style={[
            styles.dot,
            state.phase === 'ok' && styles.dotOk,
            state.phase === 'error' && styles.dotBad,
          ]}
        />
        <Text style={styles.status}>
          {state.phase === 'checking' && 'Checking…'}
          {state.phase === 'ok' && `Connected (${state.ms} ms)`}
          {state.phase === 'error' && 'Not connected'}
        </Text>
      </View>
      {state.phase === 'error' ? <Text style={styles.bad}>{state.message}</Text> : null}
      {state.phase === 'checking' && appEnv === 'staging' ? (
        <Text style={styles.muted}>Staging sleeps when idle; waking it takes up to a minute.</Text>
      ) : null}
      <Text style={styles.muted}>
        {appEnv} · {host(apiUrl)}
      </Text>
      <Button
        label="Check again"
        variant="secondary"
        onPress={check}
        loading={state.phase === 'checking'}
      />
    </Card>
  );
}

const styles = StyleSheet.create({
  card: { alignSelf: 'stretch', gap: space.sm },
  kicker: {
    fontSize: font.caption,
    fontWeight: '800',
    color: colors.teal,
    textTransform: 'uppercase',
    letterSpacing: 0.6,
  },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  dot: { width: 10, height: 10, borderRadius: radius.pill, backgroundColor: colors.line },
  dotOk: { backgroundColor: colors.teal },
  dotBad: { backgroundColor: colors.accent },
  status: { fontSize: font.body, fontWeight: '700', color: colors.ink },
  bad: { fontSize: font.small, color: colors.accentDark, lineHeight: leading.small },
  muted: { fontSize: font.small, color: colors.muted, lineHeight: leading.small },
});
