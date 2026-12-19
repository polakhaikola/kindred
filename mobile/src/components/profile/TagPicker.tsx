import { useEffect, useState } from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';

import { api, errorMessage, type ProfileOut, type TagOut } from '@/api';
import { Button } from '@/components/Button';
import { Chip } from '@/components/Chip';
import { colors, font, leading, space } from '@/theme';

const CATEGORIES: { key: TagOut['category']; title: string }[] = [
  { key: 'interest', title: 'Interests' },
  { key: 'music', title: 'Music' },
  { key: 'film', title: 'Films and shows' },
  { key: 'work_style', title: 'How you study' },
  { key: 'goal', title: "What you're here for" },
];

function capitalise(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

type Props = { profile: ProfileOut; onChanged: () => void };

/** Pick tags from the shared list; each tap saves at once. */
export function TagPicker({ profile, onChanged }: Props) {
  const [vocabulary, setVocabulary] = useState<TagOut[] | null>(null);
  const [mine, setMine] = useState<Set<string>>(() => new Set(profile.tags.map((t) => t.slug)));
  const [problem, setProblem] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let live = true;
    api
      ?.get('/tags', { timeoutMs: 70_000 })
      .then((tags) => live && setVocabulary(tags))
      .catch((error: unknown) => live && setProblem(errorMessage(error)));
    return () => {
      live = false;
    };
  }, [attempt]);

  async function toggle(slug: string) {
    if (!api) return;
    const had = mine.has(slug);
    const next = new Set(mine);
    if (had) next.delete(slug);
    else next.add(slug);
    setMine(next); // show it at once; undo if the server says no
    setProblem(null);
    try {
      if (had) await api.delete('/profile/tags/{slug}', { params: { slug } });
      else await api.post('/profile/tags', { slug });
      onChanged();
    } catch (error) {
      setMine(mine);
      setProblem(errorMessage(error));
    }
  }

  if (!vocabulary) {
    return problem ? (
      <View style={styles.center}>
        <Text style={styles.problem}>{problem}</Text>
        <Button
          label="Try again"
          variant="secondary"
          onPress={() => {
            setProblem(null);
            setAttempt((n) => n + 1);
          }}
        />
      </View>
    ) : (
      <ActivityIndicator color={colors.accent} />
    );
  }

  return (
    <View style={styles.groups}>
      {problem ? <Text style={styles.problem}>{problem}</Text> : null}
      {CATEGORIES.map((cat) => (
        <View key={cat.key} style={styles.group}>
          <Text style={styles.title}>{cat.title}</Text>
          <View style={styles.chips}>
            {vocabulary
              .filter((t) => t.category === cat.key)
              .map((t) => (
                <Chip
                  key={t.slug}
                  label={capitalise(t.label)}
                  selected={mine.has(t.slug)}
                  onPress={() => void toggle(t.slug)}
                />
              ))}
          </View>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  groups: { gap: space.lg },
  group: { gap: space.sm },
  title: { fontSize: font.small, fontWeight: '700', color: colors.inkSoft },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  center: { gap: space.md, alignItems: 'center' },
  problem: { fontSize: font.small, color: colors.accentDark, lineHeight: leading.small },
});
