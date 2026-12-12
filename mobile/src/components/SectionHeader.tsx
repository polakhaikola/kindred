import { StyleSheet, Text, View } from 'react-native';

import { colors, font, space } from '@/theme';

export function SectionHeader({ title, note }: { title: string; note?: string }) {
  return (
    <View style={styles.row}>
      <Text style={styles.title} accessibilityRole="header">
        {title}
      </Text>
      {note ? <Text style={styles.note}>{note}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    alignItems: 'baseline',
    justifyContent: 'space-between',
    marginBottom: space.md,
  },
  title: { fontSize: font.title, fontWeight: '700', color: colors.ink },
  note: { fontSize: font.small, color: colors.muted },
});
