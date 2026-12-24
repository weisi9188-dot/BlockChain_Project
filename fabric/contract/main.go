// Isolated, two-organization Fabric evidence experiment.
package main

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"regexp"

	"github.com/hyperledger/fabric-chaincode-go/v2/pkg/cid"
	"github.com/hyperledger/fabric-chaincode-go/v2/shim"
	pb "github.com/hyperledger/fabric-protos-go-apiv2/peer"
)

type Audit struct{}

var digest = regexp.MustCompile("^[0-9a-f]{64}$")

func (Audit) Init(stub shim.ChaincodeStubInterface) *pb.Response {
	return shim.Success(nil)
}

func (Audit) Invoke(stub shim.ChaincodeStubInterface) *pb.Response {
	org, err := cid.GetMSPID(stub)
	if err != nil {
		return shim.Error("invalid identity")
	}
	fn, args := stub.GetFunctionAndParameters()
	if len(args) < 1 || !digest.MatchString(args[0]) {
		return shim.Error("invalid block id")
	}
	key := "dataset:" + args[0]
	record, err := stub.GetState(key)
	if err != nil {
		return shim.Error(err.Error())
	}
	switch fn {
	case "Share", "Permit", "Policy", "History":
		if record == nil {
			return shim.Error("unknown dataset")
		}
		return access(stub, org, fn, args)
	case "Register":
		if org != "Org1MSP" || record != nil {
			return shim.Error("registration denied")
		}
		record = []byte("private")
	case "Grant", "Revoke":
		if org != "Org1MSP" || record == nil {
			return shim.Error("owner only")
		}
		if fn == "Grant" {
			record = []byte("granted")
		} else {
			record = []byte("private")
		}
	case "Status":
		if record == nil {
			return shim.Error("unknown dataset")
		}
		return shim.Success(record)
	case "Audit":
		if org != "Org2MSP" || string(record) != "granted" {
			return shim.Error("audit denied")
		}
		if len(args) != 2 || !digest.MatchString(args[1]) {
			return shim.Error("invalid report digest")
		}
		key = "audit:" + args[0] + ":" + args[1]
		existing, err := stub.GetState(key)
		if err != nil || existing != nil {
			return shim.Error("duplicate or unavailable record")
		}
		record = []byte(stub.GetTxID())
	case "Receipt":
		if len(args) != 2 || !digest.MatchString(args[1]) {
			return shim.Error("invalid report digest")
		}
		receipt, err := stub.GetState("audit:" + args[0] + ":" + args[1])
		if err != nil || receipt == nil {
			return shim.Error("unknown receipt")
		}
		return shim.Success(receipt)
	default:
		return shim.Error("unknown method")
	}
	if err := stub.PutState(key, record); err != nil {
		return shim.Error(err.Error())
	}
	return shim.Success(record)
}

// One immutable calibration history per dataset in this ephemeral experiment.
type Policy struct {
	Block     string   `json:"block_id"`
	Reader    string   `json:"reader"`
	History   string   `json:"history"`
	Org       string   `json:"org"`
	Providers []string `json:"providers"`
	Revision  int      `json:"revision"`
	Tx        string   `json:"tx"`
}

func access(stub shim.ChaincodeStubInterface, org, fn string, args []string) *pb.Response {
	hk, pk := "history:"+args[0], "policy:"+args[0]
	history, err := stub.GetState(hk)
	if err != nil {
		return shim.Error(err.Error())
	}
	raw, err := stub.GetState(pk)
	var p Policy
	if err != nil || (raw != nil && json.Unmarshal(raw, &p) != nil) {
		return shim.Error("policy unavailable")
	}
	switch fn {
	case "Share":
		if org != "Org1MSP" || history != nil || len(args) != 2 || !json.Valid([]byte(args[1])) {
			return shim.Error("share denied")
		}
		var doc struct {
			Block    string                     `json:"block_id"`
			Reporter string                     `json:"reporter"`
			Records  map[string]json.RawMessage `json:"records"`
		}
		if json.Unmarshal([]byte(args[1]), &doc) != nil || doc.Block != args[0] ||
			doc.Reporter != org || len(doc.Records) != 15 {
			return shim.Error("invalid history")
		}
		if err = stub.PutState(hk, []byte(args[1])); err != nil {
			return shim.Error(err.Error())
		}
	case "Permit":
		if org != "Org1MSP" || history == nil || len(args) != 3 || !digest.MatchString(args[1]) ||
			(p.Revision > 0 && args[1] != p.Reader) {
			return shim.Error("permit denied")
		}
		var peers []string
		switch args[2] {
		case "all":
			peers = []string{"P0", "P1", "P2"}
		case "exceptP1":
			peers = []string{"P0", "P2"}
		case "off":
			peers = []string{}
		default:
			return shim.Error("unknown scope")
		}
		p = Policy{args[0], args[1], fmt.Sprintf("%x", sha256.Sum256(history)), "Org2MSP",
			peers, p.Revision + 1, stub.GetTxID()}
		raw, err = json.Marshal(p)
		if err != nil || stub.PutState(pk, raw) != nil {
			return shim.Error("policy write failed")
		}
	case "Policy":
		if raw == nil {
			return shim.Error("no policy")
		}
		return shim.Success(raw)
	case "History":
		if history == nil || (org != "Org1MSP" && (org != p.Org || len(p.Providers) == 0)) {
			return shim.Error("read denied")
		}
		return shim.Success(history)
	}
	return shim.Success(nil)
}

func main() {
	s := &shim.ChaincodeServer{
		CCID: os.Getenv("CCID"), Address: "127.0.0.1:19099", CC: Audit{},
		TLSProps: shim.TLSProperties{Disabled: true},
	}
	if err := s.Start(); err != nil {
		panic(fmt.Sprint(err))
	}
}
