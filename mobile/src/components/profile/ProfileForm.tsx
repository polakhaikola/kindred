import { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';

import { api, errorMessage, type ProfileOut } from '@/api';
import { Button } from '@/components/Button';
import { Chip } from '@/components/Chip';
import { colors, font, leading, radius, space } from '@/theme';

const YEARS = [1, 2, 3, 4, 5] as const;

type Props = {
  profile: ProfileOut | null; // null: first save creates it
  onSaved: (profile: ProfileOut) => void;
};

/** Name, department and year. Names may be Bangla, English or both. */
export function ProfileForm({ profile, onSaved }: Props) {
  const [name, setName] = useState(profile?.display_name ?? '');
  const [department, setDepartment] = useState(profile?.department ?? '');
  const [year, setYear] = useState<number | null>(profile?.year_of_study ?? null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const changed =
    !profile ||
    name.trim() !== profile.display_name ||
    (department.trim() || null) !== profile.department ||
    year !== profile.year_of_study;

  async function save() {
    if (!api || !name.trim()) return;
    setSaving(true);
    setMessage(null);
    try {
      const saved = await api.patch('/profile', {
        display_name: name.trim(),
        department: department.trim() || null,
        year_of_study: year,
      });
      onSaved(saved);
      setMessage('Saved.');
    } catch (error) {
      setMessage(errorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <View style={styles.form}>
      <Text style={styles.label}>Name others see</Text>
      <TextInput
        accessibilityLabel="Name others see"
        style={styles.input}
        value={name}
        onChangeText={setName}
        placeholder="First name, e.g. Nusrat or নুসরাত"
        placeholderTextColor={colors.muted}
        maxLength={40}
        autoCapitalize="words"
      />
      <Text style={styles.label}>Department</Text>
      <TextInput
        accessibilityLabel="Department"
        style={styles.input}
        value={department}
        onChangeText={setDepartment}
        placeholder="e.g. CSE"
        placeholderTextColor={colors.muted}
        maxLength={80}
        autoCapitalize="characters"
      />
      <Text style={styles.label}>Year</Text>
      <View style={styles.row}>
        {YEARS.map((y) => (
          <Chip
            key={y}
            label={y === 5 ? '5+' : String(y)}
            selected={year === y}
            onPress={() => setYear(year === y ? null : y)}
          />
        ))}
      </View>
      <Button
        label={profile ? 'Save changes' : 'Create my profile'}
        onPress={() => void save()}
        loading={saving}
        disabled={!name.trim() || !changed}
      />
      {message ? (
        <Text style={styles.message} accessibilityLiveRegion="polite">
          {message}
        </Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  form: { gap: space.sm },
  label: { fontSize: font.small, fontWeight: '700', color: colors.inkSoft, marginTop: space.xs },
  input: {
    minHeight: 48,
    borderWidth: 1.5,
    borderColor: colors.line,
    borderRadius: radius.md,
    paddingHorizontal: space.lg,
    fontSize: font.body,
    color: colors.ink,
    backgroundColor: colors.surface,
  },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm, marginBottom: space.sm },
  message: { fontSize: font.small, color: colors.muted, lineHeight: leading.small },
});
