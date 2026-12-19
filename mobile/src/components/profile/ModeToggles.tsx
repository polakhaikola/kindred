import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { ActivityIndicator, StyleSheet, Switch, Text, View } from 'react-native';

import { api, errorMessage, type ModesOut } from '@/api';
import { Button } from '@/components/Button';
import { colors, font, leading, space } from '@/theme';

type Props = { onChanged: () => void };

/** Friends and study switches. Dating only opens through its own opt-in screen. */
export function ModeToggles({ onChanged }: Props) {
  const [modes, setModes] = useState<ModesOut | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Reload when Profile comes back into view, e.g. after the dating opt-in screen.
  useFocusEffect(
    useCallback(() => {
      let live = true;
      api
        ?.get('/modes', { timeoutMs: 70_000 })
        .then((m) => live && setModes(m))
        .catch((error: unknown) => live && setProblem(errorMessage(error)));
      return () => {
        live = false;
      };
    }, []),
  );

  async function change(update: { friends?: boolean; study?: boolean; dating?: false }) {
    if (!api) return;
    setSaving(true);
    setProblem(null);
    try {
      setModes(await api.patch('/modes', update));
      onChanged();
    } catch (error) {
      setProblem(errorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  if (!modes) {
    return problem ? (
      <Text style={styles.problem}>{problem}</Text>
    ) : (
      <ActivityIndicator color={colors.accent} />
    );
  }

  return (
    <View style={styles.list}>
      <Row
        title="Friends"
        text="Meet people with the same interests."
        value={modes.friends}
        disabled={saving}
        onChange={(v) => void change({ friends: v })}
      />
      <Row
        title="Study partners"
        text="Find people who study the way you do."
        value={modes.study}
        disabled={saving}
        onChange={(v) => void change({ study: v })}
      />
      {modes.dating ? (
        <Row
          title="Dating"
          text="On. Switch off any time; your dating consent is withdrawn."
          value
          disabled={saving}
          onChange={() => void change({ dating: false })}
        />
      ) : (
        <View style={styles.dating}>
          <View style={styles.flex}>
            <Text style={styles.title}>Dating</Text>
            <Text style={styles.text}>Off. Separate and optional, with its own screen.</Text>
          </View>
          <Button label="Learn more" variant="secondary" onPress={() => router.push('/dating')} />
        </View>
      )}
      {problem ? <Text style={styles.problem}>{problem}</Text> : null}
    </View>
  );
}

function Row(props: {
  title: string;
  text: string;
  value: boolean;
  disabled: boolean;
  onChange: (value: boolean) => void;
}) {
  return (
    <View style={styles.row}>
      <View style={styles.flex}>
        <Text style={styles.title}>{props.title}</Text>
        <Text style={styles.text}>{props.text}</Text>
      </View>
      <Switch
        accessibilityLabel={props.title}
        value={props.value}
        disabled={props.disabled}
        onValueChange={props.onChange}
        trackColor={{ true: colors.teal, false: colors.line }}
        thumbColor={colors.surface}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  list: { gap: space.lg },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  dating: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  flex: { flex: 1 },
  title: { fontSize: font.body, fontWeight: '700', color: colors.ink, lineHeight: leading.body },
  text: { fontSize: font.small, color: colors.muted, lineHeight: leading.small },
  problem: { fontSize: font.small, color: colors.accentDark, lineHeight: leading.small },
});
