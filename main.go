package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"sort"
	"text/tabwriter"
	"time"
)

const dataFile = "keydb.json"

type KeyRecord struct {
	Key       string    `json:"key"`
	Namespace string    `json:"namespace"`
	TTLDays   int       `json:"ttl_days"`
	Desc      string    `json:"desc"`
	CreatedAt time.Time `json:"created_at"`
}

func loadRecords() ([]KeyRecord, error) {
	data, err := os.ReadFile(dataFile)
	if err != nil {
		if os.IsNotExist(err) {
			return []KeyRecord{}, nil
		}
		return nil, err
	}
	var records []KeyRecord
	if len(data) == 0 {
		return []KeyRecord{}, nil
	}
	err = json.Unmarshal(data, &records)
	return records, err
}

func saveRecords(records []KeyRecord) error {
	data, err := json.MarshalIndent(records, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(dataFile, data, 0644)
}

func (r *KeyRecord) ExpireAt() time.Time {
	return r.CreatedAt.Add(time.Duration(r.TTLDays) * 24 * time.Hour)
}

func (r *KeyRecord) RemainingTTL() time.Duration {
	return time.Until(r.ExpireAt())
}

func (r *KeyRecord) IsExpired() bool {
	return r.RemainingTTL() <= 0
}

func formatDuration(d time.Duration) string {
	if d < 0 {
		return "已过期"
	}
	days := int(d / (24 * time.Hour))
	hours := int((d % (24 * time.Hour)) / time.Hour)
	minutes := int((d % time.Hour) / time.Minute)
	if days > 0 {
		return fmt.Sprintf("%d天%d小时", days, hours)
	}
	if hours > 0 {
		return fmt.Sprintf("%d小时%d分钟", hours, minutes)
	}
	return fmt.Sprintf("%d分钟", minutes)
}

func cmdAdd(args []string) {
	fs := flag.NewFlagSet("add", flag.ExitOnError)
	key := fs.String("key", "", "Redis键名")
	namespace := fs.String("namespace", "", "命名空间")
	ttlDays := fs.Int("ttl-days", 0, "TTL天数")
	desc := fs.String("desc", "", "描述")
	fs.Parse(args)

	if *key == "" || *namespace == "" {
		fmt.Println("错误: --key, --namespace, --ttl-days 为必填参数")
		fs.PrintDefaults()
		os.Exit(1)
	}
	if *ttlDays <= 0 {
		fmt.Println("错误: --ttl-days 必须是正整数")
		os.Exit(1)
	}

	records, err := loadRecords()
	if err != nil {
		fmt.Printf("加载数据失败: %v\n", err)
		os.Exit(1)
	}

	for i, r := range records {
		if r.Key == *key {
			records[i] = KeyRecord{
				Key:       *key,
				Namespace: *namespace,
				TTLDays:   *ttlDays,
				Desc:      *desc,
				CreatedAt: time.Now(),
			}
			err = saveRecords(records)
			if err != nil {
				fmt.Printf("保存数据失败: %v\n", err)
				os.Exit(1)
			}
			fmt.Printf("已更新键: %s\n", *key)
			return
		}
	}

	records = append(records, KeyRecord{
		Key:       *key,
		Namespace: *namespace,
		TTLDays:   *ttlDays,
		Desc:      *desc,
		CreatedAt: time.Now(),
	})

	err = saveRecords(records)
	if err != nil {
		fmt.Printf("保存数据失败: %v\n", err)
		os.Exit(1)
	}

	fmt.Printf("已添加键: %s\n", *key)
}

func cmdList(args []string) {
	fs := flag.NewFlagSet("list", flag.ExitOnError)
	namespace := fs.String("namespace", "", "命名空间（可选，不填则显示所有）")
	fs.Parse(args)

	records, err := loadRecords()
	if err != nil {
		fmt.Printf("加载数据失败: %v\n", err)
		os.Exit(1)
	}

	var filtered []KeyRecord
	for _, r := range records {
		if *namespace == "" || r.Namespace == *namespace {
			filtered = append(filtered, r)
		}
	}

	if len(filtered) == 0 {
		fmt.Println("没有找到记录")
		return
	}

	sort.Slice(filtered, func(i, j int) bool {
		if filtered[i].Namespace != filtered[j].Namespace {
			return filtered[i].Namespace < filtered[j].Namespace
		}
		return filtered[i].ExpireAt().Before(filtered[j].ExpireAt())
	})

	w := tabwriter.NewWriter(os.Stdout, 0, 0, 2, ' ', 0)
	fmt.Fprintln(w, "键名\t命名空间\tTTL(天)\t剩余时间\t创建时间\t过期时间\t描述")
	fmt.Fprintln(w, "----\t--------\t-------\t--------\t--------\t--------\t----")
	for _, r := range filtered {
		fmt.Fprintf(w, "%s\t%s\t%d\t%s\t%s\t%s\t%s\n",
			r.Key,
			r.Namespace,
			r.TTLDays,
			formatDuration(r.RemainingTTL()),
			r.CreatedAt.Format("2006-01-02 15:04:05"),
			r.ExpireAt().Format("2006-01-02 15:04:05"),
			r.Desc,
		)
	}
	w.Flush()
}

func cmdExpiring(args []string) {
	fs := flag.NewFlagSet("expiring", flag.ExitOnError)
	hours := fs.Int("hours", 24, "即将到期的小时数")
	fs.Parse(args)

	records, err := loadRecords()
	if err != nil {
		fmt.Printf("加载数据失败: %v\n", err)
		os.Exit(1)
	}

	threshold := time.Duration(*hours) * time.Hour

	var expiring []KeyRecord
	for _, r := range records {
		remaining := r.RemainingTTL()
		if remaining > 0 && remaining <= threshold {
			expiring = append(expiring, r)
		}
	}

	if len(expiring) == 0 {
		fmt.Printf("没有找到 %d 小时内即将到期的键\n", *hours)
		return
	}

	sort.Slice(expiring, func(i, j int) bool {
		return expiring[i].RemainingTTL() < expiring[j].RemainingTTL()
	})

	fmt.Printf("=== %d 小时内即将到期的键 ===\n\n", *hours)
	w := tabwriter.NewWriter(os.Stdout, 0, 0, 2, ' ', 0)
	fmt.Fprintln(w, "键名\t命名空间\tTTL(天)\t剩余时间\t过期时间\t描述")
	fmt.Fprintln(w, "----\t--------\t-------\t--------\t--------\t----")
	for _, r := range expiring {
		fmt.Fprintf(w, "%s\t%s\t%d\t%s\t%s\t%s\n",
			r.Key,
			r.Namespace,
			r.TTLDays,
			formatDuration(r.RemainingTTL()),
			r.ExpireAt().Format("2006-01-02 15:04:05"),
			r.Desc,
		)
	}
	w.Flush()
}

func cmdRefresh(args []string) {
	fs := flag.NewFlagSet("refresh", flag.ExitOnError)
	key := fs.String("key", "", "Redis键名")
	fs.Parse(args)

	if *key == "" {
		fmt.Println("错误: --key 为必填参数")
		fs.PrintDefaults()
		os.Exit(1)
	}

	records, err := loadRecords()
	if err != nil {
		fmt.Printf("加载数据失败: %v\n", err)
		os.Exit(1)
	}

	found := false
	for i, r := range records {
		if r.Key == *key {
			records[i].CreatedAt = time.Now()
			found = true
			break
		}
	}

	if !found {
		fmt.Printf("key '%s' 不存在\n", *key)
		os.Exit(1)
	}

	err = saveRecords(records)
	if err != nil {
		fmt.Printf("保存数据失败: %v\n", err)
		os.Exit(1)
	}

	fmt.Printf("已刷新键的TTL: %s\n", *key)
}

func cmdStats(args []string) {
	records, err := loadRecords()
	if err != nil {
		fmt.Printf("加载数据失败: %v\n", err)
		os.Exit(1)
	}

	if len(records) == 0 {
		fmt.Println("没有记录")
		return
	}

	nsStats := make(map[string]struct {
		count    int
		totalTTL int
	})

	for _, r := range records {
		stat := nsStats[r.Namespace]
		stat.count++
		stat.totalTTL += r.TTLDays
		nsStats[r.Namespace] = stat
	}

	type nsStatItem struct {
		namespace string
		count     int
		avgTTL    float64
	}

	var statsList []nsStatItem
	totalCount := 0
	totalTTL := 0
	for ns, stat := range nsStats {
		statsList = append(statsList, nsStatItem{
			namespace: ns,
			count:     stat.count,
			avgTTL:    float64(stat.totalTTL) / float64(stat.count),
		})
		totalCount += stat.count
		totalTTL += stat.totalTTL
	}

	sort.Slice(statsList, func(i, j int) bool {
		return statsList[i].count > statsList[j].count
	})

	fmt.Println("=== 各命名空间统计 ===")
	w := tabwriter.NewWriter(os.Stdout, 0, 0, 2, ' ', 0)
	fmt.Fprintln(w, "命名空间\t键数量\t平均TTL(天)\t占比")
	fmt.Fprintln(w, "--------\t------\t-----------\t----")
	for _, s := range statsList {
		percent := float64(s.count) / float64(totalCount) * 100
		fmt.Fprintf(w, "%s\t%d\t%.2f\t%.1f%%\n", s.namespace, s.count, s.avgTTL, percent)
	}
	fmt.Fprintln(w, "--------\t------\t-----------\t----")
	fmt.Fprintf(w, "总计\t%d\t%.2f\t100.0%%\n", totalCount, float64(totalTTL)/float64(totalCount))
	w.Flush()

	expiredCount := 0
	expiring24hCount := 0
	for _, r := range records {
		if r.IsExpired() {
			expiredCount++
		} else if r.RemainingTTL() <= 24*time.Hour {
			expiring24hCount++
		}
	}

	fmt.Printf("\n=== 状态概览 ===\n")
	fmt.Printf("总键数: %d\n", totalCount)
	fmt.Printf("已过期: %d (%.1f%%)\n", expiredCount, float64(expiredCount)/float64(totalCount)*100)
	fmt.Printf("24小时内到期: %d (%.1f%%)\n", expiring24hCount, float64(expiring24hCount)/float64(totalCount)*100)
}

func printUsage() {
	fmt.Println("Redis Key 生命周期管理工具")
	fmt.Println()
	fmt.Println("用法:")
	fmt.Println("  go run main.go <command> [arguments]")
	fmt.Println()
	fmt.Println("命令:")
	fmt.Println("  add         添加或更新键记录")
	fmt.Println("  list        列出键记录")
	fmt.Println("  expiring    查看即将到期的键")
	fmt.Println("  refresh     刷新键的TTL（重新从当前时间计算）")
	fmt.Println("  stats       查看统计信息")
	fmt.Println()
	fmt.Println("示例:")
	fmt.Println("  go run main.go add --key 'session:user:123' --namespace auth --ttl-days 7 --desc '用户会话'")
	fmt.Println("  go run main.go list --namespace auth")
	fmt.Println("  go run main.go expiring --hours 24")
	fmt.Println("  go run main.go refresh --key 'session:user:123'")
	fmt.Println("  go run main.go stats")
}

func main() {
	if len(os.Args) < 2 {
		printUsage()
		os.Exit(1)
	}

	cmd := os.Args[1]
	args := os.Args[2:]

	switch cmd {
	case "add":
		cmdAdd(args)
	case "list":
		cmdList(args)
	case "expiring":
		cmdExpiring(args)
	case "refresh":
		cmdRefresh(args)
	case "stats":
		cmdStats(args)
	case "-h", "--help", "help":
		printUsage()
	default:
		fmt.Printf("未知命令: %s\n", cmd)
		printUsage()
		os.Exit(1)
	}
}
