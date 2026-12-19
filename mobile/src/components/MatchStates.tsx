import { router } from 'expo-router';
import { ActivityIndicator, StyleSheet, Text } from 'react-native';

import { Button } from '@/components/Button';
import { Card } from '@/components/Card';
import type { MatchesState } from '@/lib/student-data';
import { colors, font, leading, space } from '@/theme';

type Props = { matches: MatchesState; onRetry: () => void };

/** Loading, error and "set up your profile first" states for matches. Null when ready. */
export function MatchStates({ matches, onRetry }: Props) {
  if (matches.state === 'idle' || matches.state === 'loading') {
    return (
      <Card style={styles.card}>
        <ActivityIndicator color={colors.accent} />
        <Text style={styles.text}>
          Finding today&apos;s matches… The server may take a minute to wake up.
        </Text>
      </Card>
    );
  }
  if (matches.state === 'needsProfile') {
    return (
      <Card style={styles.card}>
        <Text style={styles.title}>Set up your profile first</Text>
        <Text style={styles.text}>
          Add your name and a few interests, and Kindred finds people you&apos;ll click with.
        </Text>
        <Button label="Go to Profile" onPress={() => router.navigate('/profile')} />
      </Card>
    );
  }
  if (matches.state === 'error') {
    return (
      <Card style={styles.card}>
        <Text style={styles.title}>Couldn&apos;t load matches</Text>
        <Text style={styles.text}>{matches.message}</Text>
        <Button label="Try again" variant="secondary" onPress={onRetry} />
      </Card>
    );
  }
  return null;
}

export function NoMatches({ modeOff }: { modeOff: boolean }) {
  return (
    <Card style={styles.card}>
      <Text style={styles.title}>{modeOff ? 'This mode is switched off' : 'No matches yet'}</Text>
      <Text style={styles.text}>
        {modeOff
          ? 'Switch it on in Profile to see people here.'
          : 'Nobody else at your university fits yet. Check back tomorrow.'}
      </Text>
    </Card>
  );
}

const styles = StyleSheet.create({
  card: { alignItems: 'center', gap: space.md, padding: space.xl },
  title: { fontSize: font.title, fontWeight: '700', color: colors.ink, textAlign: 'center' },
  text: {
    fontSize: font.body,
    color: colors.muted,
    textAlign: 'center',
    lineHeight: leading.body,
  },
});
