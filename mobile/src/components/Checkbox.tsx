import { Ionicons } from '@expo/vector-icons';
import type { ReactNode } from 'react';
import { Pressable, StyleSheet, Text } from 'react-native';

import { colors, font, leading, space } from '@/theme';

type Props = { checked: boolean; onChange: (checked: boolean) => void; children: ReactNode };

/** A large, tappable checkbox row (48 dp tall at least). */
export function Checkbox({ checked, onChange, children }: Props) {
  return (
    <Pressable
      accessibilityRole="checkbox"
      accessibilityState={{ checked }}
      onPress={() => onChange(!checked)}
      style={({ pressed }) => [styles.row, pressed && { opacity: 0.8 }]}
    >
      <Ionicons
        name={checked ? 'checkbox' : 'square-outline'}
        size={26}
        color={checked ? colors.accent : colors.muted}
      />
      <Text style={styles.label}>{children}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'flex-start', gap: space.md, minHeight: 48 },
  label: {
    flex: 1,
    fontSize: font.body,
    color: colors.ink,
    lineHeight: leading.body,
    paddingTop: 2,
  },
});
